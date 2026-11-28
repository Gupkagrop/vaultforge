"""Интеграционные тесты CLI VaultForge и генерации статического веб-портала."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import httpx
import pytest

import vaultforge.cli as cli_module
from vaultforge.audit import audit_vault
from vaultforge.cache import (
    PROMPT_VERSION,
    compute_vault_fingerprint,
    load_cache,
    save_cache,
)
from vaultforge.cli import main as cli_main
from vaultforge.gigachat import (
    GigaChatClient,
    GigaChatConfig,
    PipelineResult,
    resolve_enrichments,
)
from vaultforge.models import (
    AiCacheStore,
    AiMode,
    AiNoteEnrichment,
    AuditReport,
    BuildManifest,
    FlashcardDraft,
    NoteDoc,
    VaultGraph,
    VaultSynthesisRecord,
)
from vaultforge.parser import load_vault


def _write_vault_fixture(vault_dir: Path, *, include_broken_link: bool = False) -> None:
    """Создаёт небольшое связанное хранилище заметок в tmp_path."""
    vault_dir.mkdir(parents=True, exist_ok=True)
    extra = " и [[broken-target]]" if include_broken_link else ""
    (vault_dir / "hub.md").write_text(
        f"""---
title: "Hub Note"
tags:
  - architecture
  - cli
created: "2026-11-28"
status: published
---

# Hub Note

Эта заметка описывает архитектуру конвейера и ссылается на [[worker]]{extra} и [[xss-note]].
Достаточно слов для исключения информационных предупреждений при аудите базы знаний.
""",
        encoding="utf-8",
    )
    (vault_dir / "worker.md").write_text(
        """---
title: "Worker Note"
tags:
  - concurrency
created: "2026-11-28"
status: published
---

# Worker Note

Очередь SingleFlightQueue обеспечивает последовательные вызовы GigaChat-Pro и ссылку на [[hub]].
Содержит достаточно технического текста для стабильного TF-IDF вектора.
""",
        encoding="utf-8",
    )
    (vault_dir / "xss-note.md").write_text(
        """---
title: "Safety Note"
tags:
  - security
created: "2026-11-28"
status: published
---

# Safety Note

Экранирование закрывающего тега </script> в встроенном JSON портала и ссылка на [[hub]].
Текст также включает дополнительные инженерные сведения про статический сайт.
""",
        encoding="utf-8",
    )


def test_cli_audit_returns_exit_code_1_on_broken_or_orphan_notes(tmp_path: Path) -> None:
    """Проверяет код 1 для audit при битой ссылке и при сироте с --fail-on-warnings."""
    broken_vault = tmp_path / "broken_vault"
    _write_vault_fixture(broken_vault, include_broken_link=True)
    json_out = tmp_path / "audit.json"

    code_broken = cli_main(["audit", "--vault", str(broken_vault), "--json-out", str(json_out)])
    assert code_broken == 1
    parsed = AuditReport.model_validate_json(json_out.read_text(encoding="utf-8"))
    assert parsed.passed is False
    assert parsed.broken_links == 1

    orphan_vault = tmp_path / "orphan_vault"
    _write_vault_fixture(orphan_vault, include_broken_link=False)
    (orphan_vault / "orphan.md").write_text(
        """---
title: "Orphan Note"
tags:
  - misc
created: "2026-11-28"
status: draft
---

Изолированная заметка без входящих и исходящих ссылок, но с достаточным числом слов.
""",
        encoding="utf-8",
    )
    assert cli_main(["audit", "--vault", str(orphan_vault)]) == 0
    assert cli_main(["audit", "--vault", str(orphan_vault), "--fail-on-warnings"]) == 1


def test_cli_verify_cache_detects_missing_and_stale_cache(tmp_path: Path) -> None:
    """Проверяет verify-cache (код 1 при отсутствии/устаревании кэша и 0 после enrich)."""
    vault_dir = tmp_path / "vault"
    cache_path = tmp_path / "data" / "ai_cache.json"
    _write_vault_fixture(vault_dir)

    assert cli_main(["verify-cache", "--vault", str(vault_dir), "--cache", str(cache_path)]) == 1
    assert (
        cli_main(
            [
                "enrich",
                "--vault",
                str(vault_dir),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "deterministic",
            ]
        )
        == 0
    )
    assert cli_main(["verify-cache", "--vault", str(vault_dir), "--cache", str(cache_path)]) == 0

    (vault_dir / "worker.md").write_text(
        (vault_dir / "worker.md").read_text(encoding="utf-8") + "\nИзменение текста.\n",
        encoding="utf-8",
    )
    assert cli_main(["verify-cache", "--vault", str(vault_dir), "--cache", str(cache_path)]) == 1


def test_cli_build_deterministic_cached_and_strict_audit_failure(tmp_path: Path) -> None:
    """Проверяет сборку dist/ в режимах deterministic и cached, HTML/JSON и strict-audit."""
    broken_vault = tmp_path / "broken_vault"
    _write_vault_fixture(broken_vault, include_broken_link=True)
    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(broken_vault),
                "--out",
                str(tmp_path / "broken_dist"),
                "--ai-mode",
                "deterministic",
                "--strict-audit",
            ]
        )
        == 1
    )

    vault_dir = tmp_path / "clean_vault"
    _write_vault_fixture(vault_dir)
    cache_path = tmp_path / "ai_cache.json"
    det_dist = tmp_path / "dist_det"
    cached_dist = tmp_path / "dist_cached"

    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(vault_dir),
                "--out",
                str(det_dist),
                "--ai-mode",
                "deterministic",
                "--strict-audit",
                "--fail-on-warnings",
            ]
        )
        == 0
    )

    assert (
        cli_main(
            [
                "enrich",
                "--vault",
                str(vault_dir),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "deterministic",
            ]
        )
        == 0
    )
    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(vault_dir),
                "--out",
                str(cached_dist),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "cached",
                "--strict-audit",
                "--fail-on-warnings",
            ]
        )
        == 0
    )

    expected_files = [
        cached_dist / "audit.json",
        cached_dist / "graph.json",
        cached_dist / "flashcards.json",
        cached_dist / "build_manifest.json",
        cached_dist / "REPORT.md",
        cached_dist / "site" / "index.html",
        cached_dist / "site" / "styles.css",
        cached_dist / "site" / "app.js",
    ]
    for path in expected_files:
        assert path.exists() and path.stat().st_size > 0

    audit_obj = AuditReport.model_validate_json(
        (cached_dist / "audit.json").read_text(encoding="utf-8")
    )
    graph_obj = VaultGraph.model_validate_json(
        (cached_dist / "graph.json").read_text(encoding="utf-8")
    )
    manifest_obj = BuildManifest.model_validate_json(
        (cached_dist / "build_manifest.json").read_text(encoding="utf-8")
    )
    cards_raw = json.loads((cached_dist / "flashcards.json").read_text(encoding="utf-8"))

    assert audit_obj.passed is True
    assert audit_obj.health_score == 100
    assert len(graph_obj.nodes) == 3
    assert manifest_obj.ai_mode == "cached"
    assert manifest_obj.cache_hits == 3
    assert manifest_obj.cache_misses == 0
    assert isinstance(cards_raw, list) and len(cards_raw) > 0

    html = (cached_dist / "site" / "index.html").read_text(encoding="utf-8")
    styles_css = (cached_dist / "site" / "styles.css").read_text(encoding="utf-8")
    app_js = (cached_dist / "site" / "app.js").read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert '<link rel="stylesheet" href="styles.css">' in html
    assert '<script src="app.js"></script>' in html
    assert len(styles_css) > 0
    assert len(app_js) > 0
    assert "innerHTML" not in app_js

    data_script_segment = html.split('<script id="vaultforge-data"', maxsplit=1)[1].split(
        '<script src="app.js">', maxsplit=1
    )[0]
    assert data_script_segment.count("</script>") == 1

    match = re.search(
        r'<script id="vaultforge-data" type="application/json">(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert match is not None
    embedded = json.loads(match.group(1).replace("<\\/", "</"))
    assert isinstance(embedded, dict)
    assert set(embedded.keys()) == {"graph", "audit", "flashcards", "manifest"}


def test_cli_build_similarity_threshold_controls_suggested_edges(tmp_path: Path) -> None:
    """Проверяет флаг --similarity-threshold и порог по умолчанию 0.05 в команде build."""
    vault_dir = tmp_path / "sim_vault"
    vault_dir.mkdir(parents=True, exist_ok=True)
    (vault_dir / "hub.md").write_text(
        """---
title: "Навигация"
tags:
  - core
created: "2026-11-28"
status: published
---

Обзорная карта ссылается на [[alpha]] и [[beta]] для структуры.
""",
        encoding="utf-8",
    )
    (vault_dir / "alpha.md").write_text(
        """---
title: "Первый"
tags:
  - mod1
created: "2026-11-28"
status: published
---

Очередь компонент протокол модуль регистр буфер канал.
""",
        encoding="utf-8",
    )
    (vault_dir / "beta.md").write_text(
        """---
title: "Второй"
tags:
  - mod2
created: "2026-11-28"
status: published
---

Очередь вектор матрица индекс кластер метрика граф.
""",
        encoding="utf-8",
    )

    out_default = tmp_path / "dist_default"
    out_strict = tmp_path / "dist_strict"
    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(vault_dir),
                "--out",
                str(out_default),
                "--ai-mode",
                "deterministic",
            ]
        )
        == 0
    )
    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(vault_dir),
                "--out",
                str(out_strict),
                "--ai-mode",
                "deterministic",
                "--similarity-threshold",
                "0.14",
            ]
        )
        == 0
    )

    default_graph = VaultGraph.model_validate_json(
        (out_default / "graph.json").read_text(encoding="utf-8")
    )
    strict_graph = VaultGraph.model_validate_json(
        (out_strict / "graph.json").read_text(encoding="utf-8")
    )
    default_suggested = [edge for edge in default_graph.edges if edge.kind == "suggested"]
    strict_suggested = [edge for edge in strict_graph.edges if edge.kind == "suggested"]

    assert {(edge.source, edge.target) for edge in default_suggested} & {
        ("alpha", "beta"),
        ("beta", "alpha"),
    }
    assert strict_suggested == []


def test_cli_enrich_passes_refresh_slug_to_resolve_enrichments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Проверяет передачу флага --refresh-slug из CLI enrich в resolve_enrichments."""
    vault_dir = tmp_path / "refresh_vault"
    _write_vault_fixture(vault_dir)
    notes = load_vault(vault_dir)
    cache_path = tmp_path / "ai_cache.json"
    captured_calls: list[tuple[AiMode, set[str] | None]] = []

    async def fake_resolve_enrichments(
        arg_notes: list[NoteDoc],
        arg_report: AuditReport,
        *,
        ai_mode: AiMode,
        cache_path: Path,
        strict_cache: bool = True,
        client: GigaChatClient | None = None,
        refresh_slugs: set[str] | None = None,
    ) -> PipelineResult:
        del arg_notes, arg_report, cache_path, strict_cache, client
        captured_calls.append((ai_mode, refresh_slugs))
        fp = compute_vault_fingerprint(notes)
        return PipelineResult(
            enrichments={},
            synthesis=VaultSynthesisRecord(
                vault_fingerprint=fp,
                model="GigaChat-Max",
                provider="gigachat",
                synthesis="Тестовый синтез.",
                prompt_version=PROMPT_VERSION,
            ),
        )

    monkeypatch.setattr(cli_module, "resolve_enrichments", fake_resolve_enrichments)
    assert (
        cli_main(
            [
                "enrich",
                "--vault",
                str(vault_dir),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "live",
                "--refresh-slug",
                "worker",
                "--refresh-slug",
                "xss-note",
            ]
        )
        == 0
    )
    assert (
        cli_main(
            [
                "enrich",
                "--vault",
                str(vault_dir),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "live",
            ]
        )
        == 0
    )
    assert captured_calls == [("live", {"worker", "xss-note"}), ("live", None)]


async def test_resolve_enrichments_refresh_slugs_forces_selective_live_reenrichment(
    tmp_path: Path,
) -> None:
    """Проверяет выборочное переобогащение при совпадении content_hash и provider == gigachat."""
    vault_dir = tmp_path / "selective_vault"
    _write_vault_fixture(vault_dir)
    notes = load_vault(vault_dir)
    report = audit_vault(str(vault_dir), notes)
    cache_path = tmp_path / "ai_cache.json"

    fp = compute_vault_fingerprint(notes)
    initial_notes = {
        note.slug: AiNoteEnrichment(
            content_hash=note.content_hash,
            model="GigaChat-Pro",
            provider="gigachat",
            summary=f"Старое саммари {note.slug}",
            suggested_tags=["cached"],
            flashcards=[FlashcardDraft(question=f"Старый вопрос {note.slug}?", answer="Ответ")],
            prompt_version=PROMPT_VERSION,
        )
        for note in notes
    }
    save_cache(
        cache_path,
        AiCacheStore(
            notes=initial_notes,
            synthesis={
                fp: VaultSynthesisRecord(
                    vault_fingerprint=fp,
                    model="GigaChat-Max",
                    provider="gigachat",
                    synthesis="Существующий синтез.",
                    prompt_version=PROMPT_VERSION,
                )
            },
        ),
    )

    observed_prompts: list[tuple[str, str]] = []

    async def selective_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth"):
            return httpx.Response(
                200,
                json={"access_token": "tok-sel", "expires_at": int((time.time() + 1800) * 1000)},
            )
        payload = json.loads(request.content.decode("utf-8"))
        assert isinstance(payload, dict)
        messages = payload["messages"]
        observed_prompts.append((str(messages[0]["content"]), str(messages[1]["content"])))
        reply = json.dumps(
            {
                "summary": "Обновлённое саммари для worker.",
                "suggested_tags": ["single-flight"],
                "flashcards": [
                    {
                        "question": "Как работает SingleFlightQueue?",
                        "answer": "Гарантирует «однопоточный» вызов через asyncio.Lock.",
                    }
                ],
            },
            ensure_ascii=False,
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": reply}}], "usage": {"total_tokens": 64}},
        )

    config = GigaChatConfig(credentials="dummy", ca_bundle=None)
    async with GigaChatClient(config, transport=httpx.MockTransport(selective_handler)) as client:
        res = await resolve_enrichments(
            notes,
            report,
            ai_mode="live",
            cache_path=cache_path,
            client=client,
            refresh_slugs={"worker"},
        )

    assert res.cache_hits == len(notes) - 1
    assert res.cache_misses == 1
    assert res.live_calls == 1
    assert len(observed_prompts) == 1
    system_prompt, user_prompt = observed_prompts[0]
    assert "Запрещено создавать карточки про JSON, кавычки или правила форматирования." in (
        system_prompt
    )
    assert "Вопросы должны касаться только инженерной сути заметки." in system_prompt
    assert "«ёлочки»" in system_prompt
    assert "Worker Note" in user_prompt

    persisted = load_cache(cache_path)
    assert persisted.notes["worker"].summary == "Обновлённое саммари для worker."
    assert persisted.notes["hub"].summary == "Старое саммари hub"
    assert persisted.notes["xss-note"].summary == "Старое саммари xss-note"

    # В режиме cached флаг refresh_slugs не должен вызывать ошибку валидации кэша.
    cached_res = await resolve_enrichments(
        notes,
        report,
        ai_mode="cached",
        cache_path=cache_path,
        strict_cache=True,
        refresh_slugs={"worker"},
    )
    assert cached_res.cache_hits == len(notes)
    assert cached_res.cache_misses == 0
    assert cached_res.live_calls == 0
