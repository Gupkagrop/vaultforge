"""Pydantic-модели данных для заметок, аудита, графа знаний и кэша GigaChat."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AiMode = Literal["deterministic", "cached", "live"]
AuditSeverity = Literal["error", "warning", "info"]
EdgeKind = Literal["wikilink", "suggested"]
ProviderKind = Literal["gigachat", "deterministic"]


class NoteDoc(BaseModel):
    """Нормализованное представление одной Markdown-заметки из хранилища."""

    slug: str
    rel_path: str
    title: str
    aliases: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    created: str | None = None
    status: str | None = None
    headings: list[str] = Field(default_factory=list)
    wikilinks: list[str] = Field(default_factory=list)
    word_count: int
    content_hash: str
    plain_text: str
    raw_markdown: str
    has_unclosed_fence: bool = False
    frontmatter_valid: bool = True
    frontmatter_errors: list[str] = Field(default_factory=list)


class AuditIssue(BaseModel):
    """Отдельное замечание аудита качества базы знаний."""

    code: str
    severity: AuditSeverity
    note_path: str
    message: str
    target: str | None = None


class AuditReport(BaseModel):
    """Сводный отчёт проверки целостности заметок и связей."""

    vault_dir: str
    total_notes: int
    total_links: int
    broken_links: int
    orphan_notes: int
    health_score: int
    passed: bool
    issues: list[AuditIssue] = Field(default_factory=list)


class FlashcardDraft(BaseModel):
    """Пара вопрос-ответ, сгенерированная для заметки."""

    question: str
    answer: str


class Flashcard(BaseModel):
    """Карточка активного повторения с привязкой к заметке."""

    id: str
    note_slug: str
    note_title: str
    question: str
    answer: str
    source: ProviderKind


class AiNoteEnrichment(BaseModel):
    """Кэшируемый результат обогащения одной заметки."""

    content_hash: str
    model: str
    provider: ProviderKind
    summary: str
    suggested_tags: list[str] = Field(default_factory=list)
    flashcards: list[FlashcardDraft] = Field(default_factory=list)
    prompt_version: str = "v1"


class VaultSynthesisRecord(BaseModel):
    """Кэшируемый результат кросс-заметочного синтеза по всему хранилищу."""

    vault_fingerprint: str
    model: str
    provider: ProviderKind
    synthesis: str
    prompt_version: str = "v1"


class AiCacheStore(BaseModel):
    """Корневой формат детерминированного JSON-кэша `data/ai_cache.json`."""

    schema_version: str = "1.0"
    notes: dict[str, AiNoteEnrichment] = Field(default_factory=dict)
    synthesis: dict[str, VaultSynthesisRecord] = Field(default_factory=dict)


class GraphNode(BaseModel):
    """Узел графа знаний для JSON и SVG-портала."""

    id: str
    label: str
    rel_path: str
    tags: list[str] = Field(default_factory=list)
    suggested_tags: list[str] = Field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0
    pagerank: float = 0.0
    x: float = 0.0
    y: float = 0.0
    summary: str = ""
    word_count: int = 0
    headings: list[str] = Field(default_factory=list)
    plain_excerpt: str = ""


class GraphEdge(BaseModel):
    """Направленное или рекомендованное ребро графа знаний."""

    source: str
    target: str
    kind: EdgeKind
    weight: float = 1.0


class VaultGraph(BaseModel):
    """Полный граф заметок, связей и тематических кластеров."""

    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    clusters: dict[str, list[str]] = Field(default_factory=dict)


class BuildManifest(BaseModel):
    """Телеметрия сборки портала и работы однопоточного ИИ-конвейера."""

    generated_at: str
    ai_mode: AiMode
    ai_provider_summary: str
    vault_synthesis: str
    note_count: int
    flashcard_count: int
    health_score: int
    cache_hits: int
    cache_misses: int
    live_calls: int
    total_tokens: int
    audit_passed: bool
