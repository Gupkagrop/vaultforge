"""Детерминированный JSON-кэш обогащений и офлайн-резервный генератор саммари/карточек."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path

from vaultforge.graph import tokenize_text
from vaultforge.models import (
    AiCacheStore,
    AiNoteEnrichment,
    AuditReport,
    FlashcardDraft,
    NoteDoc,
    VaultSynthesisRecord,
)

PROMPT_VERSION = "v1"


class CacheValidationError(RuntimeError):
    """Ошибка отсутствия или устаревания кэша в строгом cached-режиме."""


def compute_vault_fingerprint(notes: list[NoteDoc]) -> str:
    """Вычисляет детерминированный SHA-256 отпечаток всего состава и хэшей заметок."""
    payload = "\n".join(
        f"{n.rel_path}:{n.content_hash}" for n in sorted(notes, key=lambda x: x.slug)
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_cache(cache_path: Path) -> AiCacheStore:
    """Загружает JSON-кэш с диска или возвращает пустое хранилище, если файла нет."""
    if not cache_path.exists():
        return AiCacheStore()
    raw = json.loads(cache_path.read_text(encoding="utf-8"))
    return AiCacheStore.model_validate(raw)


def save_cache(cache_path: Path, store: AiCacheStore) -> None:
    """Атомарно сохраняет JSON-кэш с сортировкой ключей для чистых git-диффов."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    ordered = AiCacheStore(
        schema_version=store.schema_version,
        notes=dict(sorted(store.notes.items())),
        synthesis=dict(sorted(store.synthesis.items())),
    )
    serialized = (
        json.dumps(ordered.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True)
        + "\n"
    )
    fd, tmp_name = tempfile.mkstemp(dir=str(cache_path.parent), prefix=".ai_cache_", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(serialized)
        os.replace(tmp_path, cache_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def build_deterministic_enrichment(note: NoteDoc) -> AiNoteEnrichment:
    """Генерирует детерминированное саммари, теги и 2 карточки без вызова внешней LLM."""
    sentences = [
        chunk.strip()
        for chunk in re.split(r"(?<=[.!?])\s+", note.plain_text)
        if len(chunk.strip()) >= 25
    ]
    summary = " ".join(sentences[:2]) if sentences else note.plain_text[:220]
    if len(summary) > 260:
        summary = summary[:257].rstrip() + "…"

    freq = Counter(t for t in tokenize_text(note.plain_text) if t not in note.tags)
    suggested_tags = [word for word, _ in freq.most_common(3)]

    flashcards: list[FlashcardDraft] = []
    if note.headings:
        heading_preview = "; ".join(note.headings[:4])
        flashcards.append(
            FlashcardDraft(
                question=f"Какие ключевые разделы раскрывает заметка «{note.title}»?",
                answer=heading_preview,
            )
        )
    if summary:
        flashcards.append(
            FlashcardDraft(
                question=f"В чём основная инженерная идея заметки «{note.title}»?",
                answer=summary,
            )
        )

    return AiNoteEnrichment(
        content_hash=note.content_hash,
        model="deterministic-tfidf-v1",
        provider="deterministic",
        summary=summary or f"Заметка «{note.title}» ({note.word_count} слов).",
        suggested_tags=suggested_tags,
        flashcards=flashcards,
        prompt_version=PROMPT_VERSION,
    )


def build_deterministic_synthesis(
    notes: list[NoteDoc],
    report: AuditReport,
    fingerprint: str,
) -> VaultSynthesisRecord:
    """Формирует детерминированный синтез базы знаний по тегам и статистике связей."""
    tag_counts: Counter[str] = Counter(tag for note in notes for tag in note.tags)
    top_tags = ", ".join(f"#{tag} ({cnt})" for tag, cnt in tag_counts.most_common(5)) or "без тегов"
    text = (
        f"База знаний содержит {report.total_notes} заметок и "
        f"{report.total_links} внутренних связей "
        f"(Health Score {report.health_score}/100). Доминирующие тематические кластеры: {top_tags}."
    )
    return VaultSynthesisRecord(
        vault_fingerprint=fingerprint,
        model="deterministic-tfidf-v1",
        provider="deterministic",
        synthesis=text,
        prompt_version=PROMPT_VERSION,
    )
