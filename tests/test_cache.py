"""Модульные тесты контент-адресуемого кэша и детерминированного обогащения."""

from __future__ import annotations

import json
from pathlib import Path

from vaultforge.audit import audit_vault
from vaultforge.cache import (
    PROMPT_VERSION,
    build_deterministic_enrichment,
    build_deterministic_synthesis,
    compute_vault_fingerprint,
    load_cache,
    save_cache,
)
from vaultforge.models import AiCacheStore, NoteDoc


def _sample_note(slug: str, content_hash: str, text: str) -> NoteDoc:
    """Создаёт тестовую модель NoteDoc с предсказуемыми параметрами."""
    return NoteDoc(
        slug=slug,
        rel_path=f"{slug}.md",
        title=f"Заметка {slug}",
        tags=["python", "cache"],
        headings=["Введение", "Контроль хэшей"],
        wikilinks=[],
        word_count=len(text.split()),
        content_hash=content_hash,
        plain_text=text,
        raw_markdown=text,
    )


def test_compute_vault_fingerprint_is_order_independent() -> None:
    """Проверяет инвариантность отпечатка хранилища к порядку заметок и чувствительность к хэшу."""
    note_a = _sample_note("alpha", "hash-a", "Первое предложение для проверки отпечатка хранилища.")
    note_b = _sample_note("beta", "hash-b", "Второе предложение для проверки отпечатка хранилища.")
    note_b_changed = _sample_note(
        "beta",
        "hash-b2",
        "Второе предложение для проверки отпечатка хранилища.",
    )

    fp_ab = compute_vault_fingerprint([note_a, note_b])
    fp_ba = compute_vault_fingerprint([note_b, note_a])
    fp_changed = compute_vault_fingerprint([note_a, note_b_changed])

    assert fp_ab == fp_ba
    assert len(fp_ab) == 64
    assert fp_changed != fp_ab


def test_load_and_save_cache_roundtrip_is_sorted_and_atomic(tmp_path: Path) -> None:
    """Проверяет чтение отсутствующего кэша, атомарную запись и сортировку ключей JSON."""
    cache_path = tmp_path / "nested" / "ai_cache.json"
    empty = load_cache(cache_path)
    assert empty.notes == {}
    assert empty.synthesis == {}

    note_b = _sample_note("beta", "hash-b", "Подробный разбор однопоточных очередей и кэша.")
    note_a = _sample_note("alpha", "hash-a", "Подробный разбор парсера Markdown и графа связей.")
    report = audit_vault(str(tmp_path), [note_b, note_a])
    fp = compute_vault_fingerprint([note_b, note_a])

    store = AiCacheStore(
        notes={
            "beta": build_deterministic_enrichment(note_b),
            "alpha": build_deterministic_enrichment(note_a),
        },
        synthesis={fp: build_deterministic_synthesis([note_b, note_a], report, fp)},
    )
    save_cache(cache_path, store)

    raw_text = cache_path.read_text(encoding="utf-8")
    assert raw_text.endswith("\n")
    parsed = json.loads(raw_text)
    assert isinstance(parsed, dict)
    assert list(parsed["notes"].keys()) == ["alpha", "beta"]
    assert not list(cache_path.parent.glob(".ai_cache_*.tmp"))

    reloaded = load_cache(cache_path)
    assert reloaded == AiCacheStore(
        schema_version=store.schema_version,
        notes={"alpha": store.notes["alpha"], "beta": store.notes["beta"]},
        synthesis=store.synthesis,
    )


def test_deterministic_enrichment_and_synthesis_fields() -> None:
    """Проверяет генерацию саммари, исключение дублей тегов, карточки и текст синтеза."""
    note = _sample_note(
        "tls",
        "hash-tls",
        "Корневые сертификаты Минцифры обеспечивают корректную TLS-верификацию GigaChat API. "
        "Откат к системному хранилищу в live-режиме запрещён политикой безопасности. "
        "Сертификаты сертификаты телеметрия телеметрия.",
    )
    enrichment = build_deterministic_enrichment(note)

    assert enrichment.provider == "deterministic"
    assert enrichment.model == "deterministic-tfidf-v1"
    assert enrichment.content_hash == "hash-tls"
    assert enrichment.prompt_version == PROMPT_VERSION
    assert len(enrichment.flashcards) == 2
    assert len(enrichment.suggested_tags) <= 3
    assert set(enrichment.suggested_tags).isdisjoint(set(note.tags))

    report = audit_vault("vault", [note])
    synthesis = build_deterministic_synthesis([note], report, "fp-123")
    assert synthesis.vault_fingerprint == "fp-123"
    assert "1 заметок" in synthesis.synthesis
    assert "#python" in synthesis.synthesis
