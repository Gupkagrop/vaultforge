"""Однопоточный клиент GigaChat API на базе SingleFlightQueue и роутинга тарифов."""

from __future__ import annotations

import asyncio
import json
import os
import re
import ssl
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

import httpx

from vaultforge.cache import (
    PROMPT_VERSION,
    CacheValidationError,
    build_deterministic_enrichment,
    build_deterministic_synthesis,
    compute_vault_fingerprint,
    load_cache,
    save_cache,
)
from vaultforge.models import (
    AiCacheStore,
    AiMode,
    AiNoteEnrichment,
    AuditReport,
    FlashcardDraft,
    NoteDoc,
    VaultSynthesisRecord,
)

T = TypeVar("T")

_RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})
_DEFAULT_CA_PATH = Path("certs/russian_trusted_root_ca.pem")


class GigaChatError(RuntimeError):
    """Базовая ошибка при обращении к GigaChat API."""


class GigaChatAuthError(GigaChatError):
    """Ошибка авторизации OAuth или некорректных учётных данных."""


@dataclass(slots=True)
class GigaChatConfig:
    """Конфигурация подключения к GigaChat API и лимитов однопоточного клиента."""

    credentials: str
    scope: str = "GIGACHAT_API_PERS"
    oauth_url: str = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    api_base: str = "https://gigachat.devices.sberbank.ru/api/v1"
    ca_bundle: Path | None = _DEFAULT_CA_PATH
    note_model: str = "GigaChat-Pro"
    synthesis_model: str = "GigaChat-Max"
    connect_timeout: float = 5.0
    read_timeout: float = 30.0
    max_retries: int = 3
    backoff_base_seconds: float = 0.5

    @classmethod
    def from_env(cls) -> GigaChatConfig:
        """Читает учётные данные и настройки моделей из переменных окружения."""
        credentials = os.environ.get("GIGACHAT_CREDENTIALS", "").strip()
        if not credentials:
            raise GigaChatAuthError(
                "Переменная окружения GIGACHAT_CREDENTIALS не задана для live-режима"
            )
        ca_raw = os.environ.get("GIGACHAT_CA_BUNDLE", str(_DEFAULT_CA_PATH)).strip()
        ca_path = Path(ca_raw) if ca_raw else None
        note_model = os.environ.get("GIGACHAT_NOTE_MODEL", "GigaChat-Pro").strip() or "GigaChat-Pro"
        synthesis_model = (
            os.environ.get("GIGACHAT_SYNTHESIS_MODEL", "GigaChat-Max").strip() or "GigaChat-Max"
        )
        return cls(
            credentials=credentials,
            scope=os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS").strip(),
            ca_bundle=ca_path,
            note_model=note_model,
            synthesis_model=synthesis_model,
        )


@dataclass(slots=True)
class QueueTelemetry:
    """Метрики соблюдения однопоточного инварианта SingleFlightQueue."""

    total_calls: int = 0
    retries: int = 0
    in_flight: int = 0
    peak_concurrency: int = 0


class SingleFlightQueue:
    """Строгая FIFO-очередь, гарантирующая максимум 1 одновременный запрос к API."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self.telemetry = QueueTelemetry()

    async def execute(self, operation: Callable[[], Awaitable[T]]) -> T:
        """Выполняет корутину под эксклюзивной блокировкой, поддерживая concurrency == 1."""
        async with self._lock:
            self.telemetry.in_flight += 1
            self.telemetry.peak_concurrency = max(
                self.telemetry.peak_concurrency,
                self.telemetry.in_flight,
            )
            self.telemetry.total_calls += 1
            try:
                return await operation()
            finally:
                self.telemetry.in_flight -= 1


@dataclass(slots=True)
class _TokenState:
    access_token: str = ""
    expires_at: float = 0.0


@dataclass(slots=True)
class PipelineResult:
    """Результат фазы обогащения заметок и статистики кэша/токенов."""

    enrichments: dict[str, AiNoteEnrichment]
    synthesis: VaultSynthesisRecord
    cache_hits: int = 0
    cache_misses: int = 0
    live_calls: int = 0
    total_tokens: int = 0
    provider_summary: str = ""


class GigaChatClient:
    """Асинхронный однопоточный клиент GigaChat API на базе httpx + SingleFlightQueue."""

    def __init__(
        self,
        config: GigaChatConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.config = config
        self.queue = SingleFlightQueue()
        self._sleep = sleep_fn
        self._token = _TokenState()
        self._client = self._build_http_client(transport)

    def _build_http_client(
        self,
        transport: httpx.AsyncBaseTransport | None,
    ) -> httpx.AsyncClient:
        """Создаёт httpx.AsyncClient для работы через CA Минцифры (при заданном пути)."""
        timeout = httpx.Timeout(
            connect=self.config.connect_timeout,
            read=self.config.read_timeout,
            write=10.0,
            pool=10.0,
        )
        if transport is not None:
            return httpx.AsyncClient(timeout=timeout, transport=transport)

        if self.config.ca_bundle is None:
            return httpx.AsyncClient(timeout=timeout, verify=True)

        if not self.config.ca_bundle.exists():
            raise GigaChatError(
                f"Файл CA-сертификатов не найден: {self.config.ca_bundle}. "
                "Проверьте путь GIGACHAT_CA_BUNDLE для подключения к GigaChat."
            )

        ctx = ssl.create_default_context()
        ctx.load_verify_locations(cafile=str(self.config.ca_bundle))
        return httpx.AsyncClient(timeout=timeout, verify=ctx)

    async def __aenter__(self) -> GigaChatClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Закрывает пул соединений HTTP-клиента."""
        await self._client.aclose()

    async def _ensure_access_token(self) -> str:
        """Возвращает актуальный OAuth-токен, обновляя токен за 60 секунд до истечения."""
        now = time.time()
        if self._token.access_token and now < self._token.expires_at - 60.0:
            return self._token.access_token

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": str(uuid.uuid4()),
            "Authorization": f"Basic {self.config.credentials}",
        }
        response = await self._request_with_retries(
            "POST",
            self.config.oauth_url,
            headers=headers,
            data={"scope": self.config.scope},
        )
        if response.status_code in (401, 403):
            raise GigaChatAuthError(f"Отказано в OAuth-авторизации ({response.status_code})")
        if response.status_code >= 400:
            raise GigaChatError(
                f"Ошибка получения OAuth-токена ({response.status_code}): {response.text[:200]}"
            )

        payload = response.json()
        access_token = str(payload.get("access_token", "")).strip()
        if not access_token:
            raise GigaChatAuthError("OAuth-ответ не содержит access_token")

        raw_exp = float(payload.get("expires_at", (now + 1800) * 1000))
        expires_at = raw_exp / 1000.0 if raw_exp > 1e11 else raw_exp
        self._token = _TokenState(access_token=access_token, expires_at=expires_at)
        return access_token

    async def _request_with_retries(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        data: dict[str, str] | None = None,
        json_body: dict[str, object] | None = None,
    ) -> httpx.Response:
        """Выполняет HTTP-запрос, применяя экспоненциальный backoff при 429/5xx и таймаутах."""
        last_exc: Exception | None = None
        for attempt in range(self.config.max_retries + 1):
            try:
                response = await self._client.request(
                    method,
                    url,
                    headers=headers,
                    data=data,
                    json=json_body,
                )
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt >= self.config.max_retries:
                    raise GigaChatError(
                        f"Сетевая ошибка GigaChat ({type(exc).__name__}): {exc}"
                    ) from exc
                self.queue.telemetry.retries += 1
                await self._sleep(self.config.backoff_base_seconds * (2**attempt))
                continue

            if response.status_code in _RETRYABLE_STATUSES and attempt < self.config.max_retries:
                self.queue.telemetry.retries += 1
                await self._sleep(self.config.backoff_base_seconds * (2**attempt))
                continue
            return response

        raise GigaChatError(f"Превышено число повторов запроса: {last_exc}")

    async def chat_completion(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 550,
    ) -> tuple[str, int]:
        """Последовательно выполняет запрос в /chat/completions строго через SingleFlightQueue."""

        async def _op() -> tuple[str, int]:
            token = await self._ensure_access_token()
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
            body: dict[str, object] = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            }
            url = f"{self.config.api_base.rstrip('/')}/chat/completions"
            response = await self._request_with_retries(
                "POST",
                url,
                headers=headers,
                json_body=body,
            )
            if response.status_code == 401:
                self._token = _TokenState()
                raise GigaChatAuthError("Токен GigaChat отклонён (401)")
            if response.status_code >= 400:
                raise GigaChatError(
                    f"Ошибка chat/completions ({response.status_code}): {response.text[:240]}"
                )
            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise GigaChatError("Пустой список choices в ответе GigaChat")
            content = str(choices[0]["message"]["content"]).strip()
            total_tokens = int(data.get("usage", {}).get("total_tokens", 0))
            return content, total_tokens

        return await self.queue.execute(_op)

    async def enrich_note(self, note: NoteDoc) -> tuple[AiNoteEnrichment, int]:
        """Обогащает одну заметку через тариф GigaChat-Pro за 1 структурированный запрос."""
        system_prompt = (
            "Ты инженерный ассистент по базам знаний. Верни строго валидный JSON-объект без "
            'пояснений: {"summary": "...", "suggested_tags": ["tag1", "tag2"], '
            '"flashcards": [{"question": "...", "answer": "..."}]}. '
            "Сделай 1-2 предложения summary, до 3 тегов в kebab-case и 2-3 карточки. "
            "Запрещено создавать карточки про JSON, кавычки или правила форматирования. "
            "Вопросы должны касаться только инженерной сути заметки. "
            "Внутри строковых значений используй «ёлочки» вместо двойных кавычек."
        )
        user_prompt = (
            f"Заголовок: {note.title}\n"
            f"Текущие теги: {', '.join(note.tags) or 'нет'}\n"
            f"Текст заметки:\n{note.plain_text[:3500]}"
        )
        raw, tokens = await self.chat_completion(
            model=self.config.note_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=750,
        )
        try:
            parsed = _extract_json_object(raw)
        except GigaChatError:
            repair_raw, repair_tokens = await self.chat_completion(
                model=self.config.note_model,
                system_prompt=(
                    "Верни только валидный JSON-объект. Убери лишние кавычки внутри строк "
                    "(замени их на «ёлочки») и не добавляй пояснений."
                ),
                user_prompt=raw,
                temperature=0.0,
                max_tokens=750,
            )
            tokens += repair_tokens
            parsed = _extract_json_object(repair_raw)
        raw_cards = parsed.get("flashcards")
        cards = [
            FlashcardDraft(question=str(c["question"]).strip(), answer=str(c["answer"]).strip())
            for c in (raw_cards if isinstance(raw_cards, list) else [])
            if isinstance(c, dict) and c.get("question") and c.get("answer")
        ]
        raw_tags = parsed.get("suggested_tags")
        tags = [
            str(t).strip().lower().lstrip("#")
            for t in (raw_tags if isinstance(raw_tags, list) else [])
            if str(t).strip()
        ]
        enrichment = AiNoteEnrichment(
            content_hash=note.content_hash,
            model=self.config.note_model,
            provider="gigachat",
            summary=str(parsed.get("summary", "")).strip() or note.plain_text[:200],
            suggested_tags=tags[:4],
            flashcards=cards[:3],
            prompt_version=PROMPT_VERSION,
        )
        return enrichment, tokens

    async def synthesize_vault(
        self,
        notes: list[NoteDoc],
        enrichments: dict[str, AiNoteEnrichment],
        fingerprint: str,
    ) -> tuple[VaultSynthesisRecord, int]:
        """Выполняет кросс-заметочный синтез через старшую модель GigaChat-Max."""
        system_prompt = (
            "Ты архитектор систем знаний. Исходя из списка заметок сформулируй связный синтез "
            "базы знаний (3-4 предложения на русском: ключевые темы, связи и пробелы)."
        )
        digest_lines: list[str] = []
        for note in notes[:20]:
            enrichment = enrichments.get(note.slug)
            summary = enrichment.summary if enrichment is not None else note.plain_text[:200]
            digest_lines.append(f"- {note.title} ({', '.join(note.tags)}): {summary}")
        raw, tokens = await self.chat_completion(
            model=self.config.synthesis_model,
            system_prompt=system_prompt,
            user_prompt="\n".join(digest_lines),
            max_tokens=450,
        )
        record = VaultSynthesisRecord(
            vault_fingerprint=fingerprint,
            model=self.config.synthesis_model,
            provider="gigachat",
            synthesis=raw,
            prompt_version=PROMPT_VERSION,
        )
        return record, tokens


def _extract_json_object(raw: str) -> dict[str, object]:
    """Извлекает JSON-словарь из ответа модели, удаляя code fences и лишние запятые."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    candidate = match.group(0) if match else cleaned
    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    try:
        loaded = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise GigaChatError(f"Модель вернула невалидный JSON: {exc}") from exc
    if not isinstance(loaded, dict):
        raise GigaChatError("Модель вернула JSON, но не объект")
    return {str(k): v for k, v in loaded.items()}


async def resolve_enrichments(
    notes: list[NoteDoc],
    report: AuditReport,
    *,
    ai_mode: AiMode,
    cache_path: Path,
    strict_cache: bool = True,
    client: GigaChatClient | None = None,
    refresh_slugs: set[str] | None = None,
) -> PipelineResult:
    """Разрешает обогащения и синтез в одном из явных режимов: deterministic | cached | live."""
    fingerprint = compute_vault_fingerprint(notes)
    if ai_mode == "deterministic":
        return PipelineResult(
            enrichments={note.slug: build_deterministic_enrichment(note) for note in notes},
            synthesis=build_deterministic_synthesis(notes, report, fingerprint),
            provider_summary="deterministic offline NLP (0 live calls)",
        )

    store = load_cache(cache_path)
    enrichments: dict[str, AiNoteEnrichment] = {}
    misses: list[NoteDoc] = []
    cache_hits = 0
    force_refresh = refresh_slugs if ai_mode == "live" and refresh_slugs else set()

    for note in notes:
        cached = store.notes.get(note.slug)
        provider_ok = ai_mode != "live" or (cached is not None and cached.provider == "gigachat")
        forced = note.slug in force_refresh
        if (
            not forced
            and cached
            and provider_ok
            and cached.content_hash == note.content_hash
            and cached.prompt_version == PROMPT_VERSION
        ):
            enrichments[note.slug] = cached
            cache_hits += 1
        else:
            misses.append(note)

    cached_synthesis = store.synthesis.get(fingerprint)
    synthesis_provider_ok = ai_mode != "live" or (
        cached_synthesis is not None and cached_synthesis.provider == "gigachat"
    )
    synthesis_miss = (
        cached_synthesis is None
        or not synthesis_provider_ok
        or cached_synthesis.prompt_version != PROMPT_VERSION
    )

    if ai_mode == "cached":
        if strict_cache and (misses or synthesis_miss):
            missing_slugs = ", ".join(n.slug for n in misses) or "synthesis"
            raise CacheValidationError(
                f"Кэш {cache_path} устарел или неполон (mode=cached, strict=True). "
                f"Несовпадения: {missing_slugs}"
            )
        for note in misses:
            enrichments[note.slug] = build_deterministic_enrichment(note)
        synthesis = (
            cached_synthesis
            if cached_synthesis is not None
            else build_deterministic_synthesis(notes, report, fingerprint)
        )
        providers = sorted({e.provider for e in enrichments.values()})
        return PipelineResult(
            enrichments=enrichments,
            synthesis=synthesis,
            cache_hits=cache_hits,
            cache_misses=len(misses),
            provider_summary=f"cached ({'+'.join(providers)}, 0 live calls)",
        )

    return await _run_live_pipeline(
        notes=notes,
        misses=misses,
        enrichments=enrichments,
        cached_synthesis=cached_synthesis,
        fingerprint=fingerprint,
        cache_hits=cache_hits,
        cache_path=cache_path,
        store=store,
        client=client,
    )


async def _run_live_pipeline(
    *,
    notes: list[NoteDoc],
    misses: list[NoteDoc],
    enrichments: dict[str, AiNoteEnrichment],
    cached_synthesis: VaultSynthesisRecord | None,
    fingerprint: str,
    cache_hits: int,
    cache_path: Path,
    store: AiCacheStore,
    client: GigaChatClient | None,
) -> PipelineResult:
    """Выполняет live-обогащение недостающих заметок строго последовательно (1 поток)."""
    total_tokens = 0
    live_calls = 0

    async def _process_with_client(active_client: GigaChatClient) -> VaultSynthesisRecord:
        nonlocal total_tokens, live_calls
        for note in misses:
            record, tokens = await active_client.enrich_note(note)
            enrichments[note.slug] = record
            store.notes[note.slug] = record
            save_cache(cache_path, store)
            total_tokens += tokens
            live_calls += 1

        if (
            cached_synthesis is not None
            and cached_synthesis.provider == "gigachat"
            and cached_synthesis.prompt_version == PROMPT_VERSION
        ):
            return cached_synthesis

        synthesis_rec, syn_tokens = await active_client.synthesize_vault(
            notes,
            enrichments,
            fingerprint,
        )
        store.synthesis[fingerprint] = synthesis_rec
        total_tokens += syn_tokens
        live_calls += 1
        return synthesis_rec

    if client is not None:
        synthesis = await _process_with_client(client)
    else:
        config = GigaChatConfig.from_env()
        async with GigaChatClient(config) as managed_client:
            synthesis = await _process_with_client(managed_client)

    save_cache(cache_path, store)
    return PipelineResult(
        enrichments=enrichments,
        synthesis=synthesis,
        cache_hits=cache_hits,
        cache_misses=len(misses),
        live_calls=live_calls,
        total_tokens=total_tokens,
        provider_summary="gigachat-single-stream (live)",
    )
