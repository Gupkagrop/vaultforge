"""Асинхронные тесты SingleFlightQueue, OAuth/повторов и режимов обогащения GigaChat."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import httpx
import pytest

from vaultforge.audit import audit_vault
from vaultforge.cache import (
    CacheValidationError,
    build_deterministic_enrichment,
    build_deterministic_synthesis,
    compute_vault_fingerprint,
    load_cache,
    save_cache,
)
from vaultforge.gigachat import (
    GigaChatAuthError,
    GigaChatClient,
    GigaChatConfig,
    GigaChatError,
    resolve_enrichments,
)
from vaultforge.models import AiCacheStore, NoteDoc


def _make_note(slug: str, title: str, text: str) -> NoteDoc:
    """Создаёт компактный NoteDoc для тестирования конвейера GigaChat."""
    return NoteDoc(
        slug=slug,
        rel_path=f"{slug}.md",
        title=title,
        tags=["gigachat", "architecture"],
        headings=["Механизм", "Гарантии"],
        wikilinks=[],
        word_count=len(text.split()),
        content_hash=f"sha256-{slug}",
        plain_text=text,
        raw_markdown=text,
    )


def _make_config() -> GigaChatConfig:
    """Возвращает тестовую конфигурацию с GigaChat-Pro и GigaChat-Max (без Lite)."""
    return GigaChatConfig(
        credentials="test-base64-creds",
        ca_bundle=None,
        note_model="GigaChat-Pro",
        synthesis_model="GigaChat-Max",
        max_retries=2,
        backoff_base_seconds=0.1,
    )


def test_default_models_exclude_lite_and_missing_ca_fails_loudly(tmp_path: Path) -> None:
    """Проверяет отказ от GigaChat Lite по умолчанию и ошибку при отсутствии CA-файла."""
    default_cfg = GigaChatConfig(credentials="dummy")
    assert default_cfg.note_model == "GigaChat-Pro"
    assert default_cfg.synthesis_model == "GigaChat-Max"

    missing_ca = tmp_path / "missing_ca.pem"
    with pytest.raises(GigaChatError):
        GigaChatClient(GigaChatConfig(credentials="dummy", ca_bundle=missing_ca))


async def test_single_flight_queue_enforces_peak_concurrency_one_under_gather() -> None:
    """Проверяет строгий однопоточный инвариант при 10 конкурентных вызовах asyncio.gather."""
    in_flight = 0
    observed_peak = 0
    oauth_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, observed_peak, oauth_calls
        if request.url.path.endswith("/oauth"):
            oauth_calls += 1
            return httpx.Response(
                200,
                json={"access_token": "tok-1", "expires_at": int((time.time() + 1800) * 1000)},
            )

        in_flight += 1
        observed_peak = max(observed_peak, in_flight)
        try:
            if in_flight > 1:
                return httpx.Response(429, json={"error": "too many concurrent streams"})
            await asyncio.sleep(0.01)
            payload = json.loads(request.content.decode("utf-8"))
            assert isinstance(payload, dict)
            messages = payload.get("messages", [])
            assert isinstance(messages, list)
            user_msg = messages[-1]["content"] if messages else ""
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": f"ok:{user_msg}"}}],
                    "usage": {"total_tokens": 42},
                },
            )
        finally:
            in_flight -= 1

    transport = httpx.MockTransport(handler)
    async with GigaChatClient(_make_config(), transport=transport) as client:
        results = await asyncio.gather(
            *(
                client.chat_completion(
                    model="GigaChat-Pro",
                    system_prompt="sys",
                    user_prompt=f"task-{idx}",
                )
                for idx in range(10)
            )
        )

    assert len(results) == 10
    assert all(tokens == 42 for _, tokens in results)
    assert [text for text, _ in results] == [f"ok:task-{idx}" for idx in range(10)]
    assert oauth_calls == 1
    assert observed_peak == 1
    assert client.queue.telemetry.peak_concurrency == 1
    assert client.queue.telemetry.total_calls == 10
    assert client.queue.telemetry.in_flight == 0


async def test_oauth_token_cache_and_refresh_before_expiry() -> None:
    """Проверяет кэширование OAuth-токена и обновление при приближении expires_at (< 60с)."""
    oauth_calls = 0
    seen_tokens: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal oauth_calls
        if request.url.path.endswith("/oauth"):
            oauth_calls += 1
            # Первый токен истекает через 10 секунд (внутри 60-секундного буфера обновления).
            ttl = 10.0 if oauth_calls == 1 else 1800.0
            return httpx.Response(
                200,
                json={
                    "access_token": f"token-{oauth_calls}",
                    "expires_at": int((time.time() + ttl) * 1000),
                },
            )
        seen_tokens.append(request.headers["Authorization"])
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "done"}}], "usage": {"total_tokens": 10}},
        )

    async with GigaChatClient(_make_config(), transport=httpx.MockTransport(handler)) as client:
        await client.chat_completion(model="GigaChat-Pro", system_prompt="s", user_prompt="1")
        await client.chat_completion(model="GigaChat-Pro", system_prompt="s", user_prompt="2")
        await client.chat_completion(model="GigaChat-Pro", system_prompt="s", user_prompt="3")

    assert oauth_calls == 2
    assert seen_tokens == ["Bearer token-1", "Bearer token-2", "Bearer token-2"]


async def test_exponential_retry_on_429_503_and_error_after_exhaustion() -> None:
    """Проверяет экспоненциальный backoff при 429/503 и GigaChatError после повторов."""
    completion_attempts = 0
    recorded_sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        recorded_sleeps.append(delay)

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal completion_attempts
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "tok-retry", "expires_at": int((time.time() + 1800) * 1000)},
            )
        completion_attempts += 1
        if completion_attempts == 1:
            return httpx.Response(429, text="rate limit")
        if completion_attempts == 2:
            return httpx.Response(503, text="service unavailable")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "recovered"}}],
                "usage": {"total_tokens": 15},
            },
        )

    async with GigaChatClient(
        _make_config(),
        transport=httpx.MockTransport(handler),
        sleep_fn=fake_sleep,
    ) as client:
        text, tokens = await client.chat_completion(
            model="GigaChat-Pro",
            system_prompt="sys",
            user_prompt="retry-check",
        )
        assert text == "recovered"
        assert tokens == 15
        assert recorded_sleeps == [0.1, 0.2]
        assert client.queue.telemetry.retries == 2

    async def always_503(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "tok-fail", "expires_at": int((time.time() + 1800) * 1000)},
            )
        return httpx.Response(503, text="down")

    fail_sleeps: list[float] = []

    async def record_fail_sleep(delay: float) -> None:
        fail_sleeps.append(delay)

    async with GigaChatClient(
        _make_config(),
        transport=httpx.MockTransport(always_503),
        sleep_fn=record_fail_sleep,
    ) as failing_client:
        with pytest.raises(GigaChatError):
            await failing_client.chat_completion(
                model="GigaChat-Pro",
                system_prompt="sys",
                user_prompt="fail",
            )
        assert fail_sleeps == [0.1, 0.2]


async def test_auth_errors_on_401_and_missing_env_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Проверяет GigaChatAuthError при OAuth 401, chat 401 и пустой переменной окружения."""
    monkeypatch.delenv("GIGACHAT_CREDENTIALS", raising=False)
    with pytest.raises(GigaChatAuthError):
        GigaChatConfig.from_env()

    async def oauth_401(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="invalid basic auth")

    async with GigaChatClient(_make_config(), transport=httpx.MockTransport(oauth_401)) as client:
        with pytest.raises(GigaChatAuthError):
            await client.chat_completion(model="GigaChat-Pro", system_prompt="s", user_prompt="u")

    async def chat_401(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "tok-exp", "expires_at": int((time.time() + 1800) * 1000)},
            )
        return httpx.Response(401, text="unauthorized")

    async with GigaChatClient(_make_config(), transport=httpx.MockTransport(chat_401)) as client:
        with pytest.raises(GigaChatAuthError):
            await client.chat_completion(model="GigaChat-Pro", system_prompt="s", user_prompt="u")


async def test_resolve_enrichments_deterministic_cached_and_live_modes(tmp_path: Path) -> None:
    """Проверяет режимы deterministic, cached (включая CacheValidationError) и live."""
    notes = [
        _make_note("alpha", "Alpha Queue", "Очередь предотвращает перегрузку GigaChat API."),
        _make_note("beta", "Beta Cache", "SHA-256 кэш обеспечивает воспроизводимость сборок."),
    ]
    report = audit_vault(str(tmp_path), notes)
    cache_path = tmp_path / "ai_cache.json"

    det_res = await resolve_enrichments(
        notes,
        report,
        ai_mode="deterministic",
        cache_path=cache_path,
    )
    assert det_res.live_calls == 0
    assert det_res.synthesis.provider == "deterministic"

    # В строгом cached-режиме устаревший или отсутствующий кэш обязан падать.
    with pytest.raises(CacheValidationError):
        await resolve_enrichments(
            notes,
            report,
            ai_mode="cached",
            cache_path=cache_path,
            strict_cache=True,
        )

    fp = compute_vault_fingerprint(notes)
    stale_store = AiCacheStore(
        notes={
            "alpha": build_deterministic_enrichment(notes[0]).model_copy(
                update={"content_hash": "stale-hash"}
            ),
            "beta": build_deterministic_enrichment(notes[1]),
        },
        synthesis={fp: build_deterministic_synthesis(notes, report, fp)},
    )
    save_cache(cache_path, stale_store)

    with pytest.raises(CacheValidationError):
        await resolve_enrichments(
            notes,
            report,
            ai_mode="cached",
            cache_path=cache_path,
            strict_cache=True,
        )

    # Тестируем live-режим с GigaChat-Pro (заметки), GigaChat-Max (синтез) и записью кэша.
    live_cache_path = tmp_path / "live_cache.json"
    observed_models: list[str] = []

    async def live_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "live-tok", "expires_at": int((time.time() + 1800) * 1000)},
            )
        body = json.loads(request.content.decode("utf-8"))
        assert isinstance(body, dict)
        model = str(body.get("model", ""))
        observed_models.append(model)
        if model == "GigaChat-Pro":
            reply = json.dumps(
                {
                    "summary": "Краткое инженерное саммари заметки.",
                    "suggested_tags": ["single-stream", "cache"],
                    "flashcards": [
                        {"question": "Зачем очередь?", "answer": "Для concurrency == 1."}
                    ],
                },
                ensure_ascii=False,
            )
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": reply}}], "usage": {"total_tokens": 80}},
            )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Синтез базы знаний от GigaChat-Max."}}],
                "usage": {"total_tokens": 120},
            },
        )

    async with GigaChatClient(
        _make_config(),
        transport=httpx.MockTransport(live_handler),
    ) as client:
        live_res = await resolve_enrichments(
            notes,
            report,
            ai_mode="live",
            cache_path=live_cache_path,
            client=client,
        )

    assert observed_models == ["GigaChat-Pro", "GigaChat-Pro", "GigaChat-Max"]
    assert live_res.live_calls == 3
    assert live_res.total_tokens == 280
    assert live_res.synthesis.model == "GigaChat-Max"
    assert live_res.enrichments["alpha"].model == "GigaChat-Pro"

    persisted = load_cache(live_cache_path)
    assert set(persisted.notes.keys()) == {"alpha", "beta"}
    assert fp in persisted.synthesis

    cached_res = await resolve_enrichments(
        notes,
        report,
        ai_mode="cached",
        cache_path=live_cache_path,
        strict_cache=True,
    )
    assert cached_res.cache_hits == 2
    assert cached_res.cache_misses == 0
    assert cached_res.live_calls == 0
    assert cached_res.synthesis.synthesis == "Синтез базы знаний от GigaChat-Max."


async def test_live_mode_upgrades_deterministic_cache_and_reuses_gigachat(tmp_path: Path) -> None:
    """В live-режиме deterministic-кэш обновляется на GigaChat и переиспользуется далее."""
    notes = [
        _make_note("alpha", "Alpha Queue", "Очередь для однопоточного GigaChat API."),
    ]
    report = audit_vault(str(tmp_path), notes)
    fp = compute_vault_fingerprint(notes)
    cache_path = tmp_path / "ai_cache.json"
    save_cache(
        cache_path,
        AiCacheStore(
            notes={"alpha": build_deterministic_enrichment(notes[0])},
            synthesis={fp: build_deterministic_synthesis(notes, report, fp)},
        ),
    )

    calls: list[str] = []

    async def upgrade_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "tok-up", "expires_at": int((time.time() + 1800) * 1000)},
            )
        body = json.loads(request.content.decode("utf-8"))
        model = str(body.get("model", ""))
        calls.append(model)
        if model == "GigaChat-Pro":
            payload = json.dumps(
                {
                    "summary": "Обновлённое саммари от GigaChat-Pro.",
                    "suggested_tags": ["gigachat-pro"],
                    "flashcards": [{"question": "Q?", "answer": "A."}],
                },
                ensure_ascii=False,
            )
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": payload}}],
                    "usage": {"total_tokens": 50},
                },
            )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Синтез от GigaChat-Max."}}],
                "usage": {"total_tokens": 70},
            },
        )

    async with GigaChatClient(
        _make_config(),
        transport=httpx.MockTransport(upgrade_handler),
    ) as client:
        upgraded = await resolve_enrichments(
            notes,
            report,
            ai_mode="live",
            cache_path=cache_path,
            client=client,
        )
        assert upgraded.live_calls == 2
        assert calls == ["GigaChat-Pro", "GigaChat-Max"]
        assert upgraded.enrichments["alpha"].provider == "gigachat"
        assert upgraded.synthesis.provider == "gigachat"

        reused = await resolve_enrichments(
            notes,
            report,
            ai_mode="live",
            cache_path=cache_path,
            client=client,
        )
        assert reused.live_calls == 0
        assert reused.cache_hits == 1
        assert calls == ["GigaChat-Pro", "GigaChat-Max"]


async def test_enrich_note_recovers_from_malformed_json_via_single_repair() -> None:
    """Проверяет однократное восстановление невалидного JSON от модели."""
    note = _make_note("alpha", "Alpha Note", "Текст заметки о кавычках и JSON.")
    chat_attempt = 0

    async def broken_then_fixed_handler(request: httpx.Request) -> httpx.Response:
        nonlocal chat_attempt
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "tok-rep", "expires_at": int((time.time() + 1800) * 1000)},
            )
        chat_attempt += 1
        if chat_attempt == 1:
            bad = '{"summary": "Про "кавычки" без экранирования", "suggested_tags": ["json"]}'
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": bad}}], "usage": {"total_tokens": 30}},
            )
        fixed = (
            '{"summary": "Про «кавычки» корректно", '
            '"suggested_tags": ["json"], '
            '"flashcards": [{"question": "Q", "answer": "A"}]}'
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": fixed}}], "usage": {"total_tokens": 25}},
        )

    async with GigaChatClient(
        _make_config(),
        transport=httpx.MockTransport(broken_then_fixed_handler),
    ) as client:
        enrichment, total_tokens = await client.enrich_note(note)

    assert chat_attempt == 2
    assert total_tokens == 55
    assert enrichment.summary == "Про «кавычки» корректно"
    assert len(enrichment.flashcards) == 1
