"""Модульные тесты TF-IDF векторизации, PageRank и раскладки графа знаний."""

from __future__ import annotations

import math

from vaultforge.cache import build_deterministic_enrichment
from vaultforge.graph import (
    build_vault_graph,
    compute_fruchterman_reingold_layout,
    compute_pagerank,
    compute_tfidf_vectors,
    cosine_similarity,
    tokenize_text,
)
from vaultforge.models import NoteDoc


def _make_note(
    slug: str,
    title: str,
    tags: list[str],
    plain_text: str,
    wikilinks: list[str] | None = None,
) -> NoteDoc:
    """Создаёт объект NoteDoc в памяти для детерминированных тестов графа."""
    return NoteDoc(
        slug=slug,
        rel_path=f"{slug}.md",
        title=title,
        tags=tags,
        wikilinks=wikilinks or [],
        word_count=len(plain_text.split()),
        content_hash=f"hash-{slug}",
        plain_text=plain_text,
        raw_markdown=plain_text,
    )


def test_tokenize_text_filters_stopwords_and_numbers() -> None:
    """Проверяет удаление русских и английских стоп-слов, чисел и коротких фрагментов."""
    tokens = tokenize_text("The GigaChat-Pro для 2026 and SingleFlightQueue при a-b _lock_")
    assert "gigachat-pro" in tokens
    assert "singleflightqueue" in tokens
    assert "lock" in tokens
    assert "the" not in tokens
    assert "для" not in tokens
    assert "2026" not in tokens


def test_tfidf_vectors_and_cosine_similarity_rank_related_notes_higher() -> None:
    """Проверяет L2-нормализацию TF-IDF и рост косинусного сходства для близких тем."""
    notes = [
        _make_note(
            "queue",
            "Очередь SingleFlightQueue",
            ["asyncio", "gigachat"],
            "Однопоточная очередь блокирует параллельные вызовы к GigaChat API.",
        ),
        _make_note(
            "routing",
            "Маршрутизация GigaChat",
            ["gigachat", "routing"],
            "Однопоточная очередь защищает модели GigaChat-Pro и GigaChat-Max от ошибок 429.",
        ),
        _make_note(
            "css",
            "Тёмная тема портала",
            ["wcag", "css"],
            "Контрастная палитра light-dark и фокусные рамки повышают доступность веб-интерфейса.",
        ),
    ]

    vectors = compute_tfidf_vectors(notes)
    for vec in vectors.values():
        norm = math.sqrt(sum(val * val for val in vec.values()))
        assert math.isclose(norm, 1.0, rel_tol=1e-6)

    sim_related = cosine_similarity(vectors["queue"], vectors["routing"])
    sim_unrelated = cosine_similarity(vectors["queue"], vectors["css"])
    assert sim_related > sim_unrelated
    assert cosine_similarity({}, vectors["queue"]) == 0.0


def test_pagerank_prioritizes_hub_and_preserves_probability_mass() -> None:
    """Проверяет сходимость PageRank, сумму весов ~1.0 и лидерство целевого хаба."""
    slugs = ["hub", "a", "b", "c"]
    edges = [("a", "hub"), ("b", "hub"), ("c", "hub"), ("hub", "a")]
    ranks = compute_pagerank(slugs, edges)

    assert math.isclose(sum(ranks.values()), 1.0, rel_tol=1e-4)
    assert ranks["hub"] > ranks["a"] > ranks["b"]
    assert compute_pagerank([], []) == {}


def test_fruchterman_reingold_layout_is_bounded_and_deterministic() -> None:
    """Проверяет границы координат, граничные случаи (0 и 1 узел) и повторяемость раскладки."""
    assert compute_fruchterman_reingold_layout([], []) == {}
    assert compute_fruchterman_reingold_layout(["solo"], [], width=800.0, height=520.0) == {
        "solo": (400.0, 260.0)
    }

    slugs = ["n1", "n2", "n3", "n4"]
    edges = [("n1", "n2"), ("n2", "n3"), ("n3", "n4")]
    coords_a = compute_fruchterman_reingold_layout(
        slugs, edges, width=800.0, height=520.0, padding=72.0
    )
    coords_b = compute_fruchterman_reingold_layout(
        slugs, edges, width=800.0, height=520.0, padding=72.0
    )

    assert coords_a == coords_b
    for x, y in coords_a.values():
        assert 72.0 <= x <= 728.0
        assert 72.0 <= y <= 448.0


def test_build_vault_graph_combines_wikilinks_suggestions_and_clusters() -> None:
    """Проверяет построение рёбер wikilink/suggested, степеней узлов и кластеров тегов."""
    notes = [
        _make_note(
            "hub",
            "Архитектурный хаб",
            ["architecture"],
            "Архитектура однопоточной очереди GigaChat и строгий кэш сборок.",
            wikilinks=["queue"],
        ),
        _make_note(
            "queue",
            "SingleFlightQueue",
            ["concurrency"],
            "Однопоточная очередь GigaChat исключает параллельные запросы и ошибки 429.",
            wikilinks=[],
        ),
        _make_note(
            "cache",
            "SHA-256 кэш",
            ["caching"],
            "Однопоточная очередь GigaChat и строгий кэш SHA-256 обеспечивают детерминизм сборок.",
            wikilinks=[],
        ),
    ]
    enrichments = {note.slug: build_deterministic_enrichment(note) for note in notes}
    graph = build_vault_graph(notes, enrichments, similarity_threshold=0.08)

    wikilink_edges = [(e.source, e.target) for e in graph.edges if e.kind == "wikilink"]
    suggested_edges = [e for e in graph.edges if e.kind == "suggested"]

    assert wikilink_edges == [("hub", "queue")]
    assert len(suggested_edges) >= 1
    assert all((e.source, e.target) != ("hub", "queue") for e in suggested_edges)

    node_map = {n.id: n for n in graph.nodes}
    assert node_map["hub"].out_degree == 1
    assert node_map["queue"].in_degree == 1
    assert node_map["hub"].summary == enrichments["hub"].summary
    assert graph.clusters == {
        "architecture": ["hub"],
        "caching": ["cache"],
        "concurrency": ["queue"],
    }


def test_build_vault_graph_default_threshold_surfaces_low_similarity_suggestions() -> None:
    """Проверяет порог по умолчанию similarity_threshold=0.05 для слабых связей (0.05..0.14)."""
    notes = [
        _make_note(
            "alpha",
            "Первый",
            ["mod1"],
            "очередь компонент протокол модуль регистр буфер канал",
        ),
        _make_note(
            "beta",
            "Второй",
            ["mod2"],
            "очередь вектор матрица индекс кластер метрика граф",
        ),
        _make_note(
            "gamma",
            "Третий",
            ["mod3"],
            "сертификат шифрование клиент токен повтор задержка ответ",
        ),
    ]
    vectors = compute_tfidf_vectors(notes)
    sim = cosine_similarity(vectors["alpha"], vectors["beta"])
    assert 0.05 <= sim < 0.14

    enrichments = {note.slug: build_deterministic_enrichment(note) for note in notes}
    default_graph = build_vault_graph(notes, enrichments)
    suggested_pairs = {
        (edge.source, edge.target) for edge in default_graph.edges if edge.kind == "suggested"
    }
    assert suggested_pairs & {("alpha", "beta"), ("beta", "alpha")}

    strict_graph = build_vault_graph(notes, enrichments, similarity_threshold=0.14)
    assert [edge for edge in strict_graph.edges if edge.kind == "suggested"] == []
