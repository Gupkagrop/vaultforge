"""Детерминированный TF-IDF анализатор, PageRank и раскладка графа Fruchterman-Reingold."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from vaultforge.audit import build_target_index, resolve_wikilink
from vaultforge.models import AiNoteEnrichment, GraphEdge, GraphNode, NoteDoc, VaultGraph

_TOKEN_RE = re.compile(r"[a-zA-Zа-яА-ЯёЁ0-9_-]{2,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "that",
        "with",
        "this",
        "from",
        "are",
        "was",
        "not",
        "but",
        "you",
        "use",
        "using",
        "can",
        "into",
        "для",
        "как",
        "что",
        "это",
        "или",
        "при",
        "без",
        "под",
        "над",
        "его",
        "она",
        "они",
        "все",
        "так",
        "где",
        "если",
        "только",
        "через",
    }
)


def tokenize_text(text: str) -> list[str]:
    """Разбивает текст на нормализованные токены с фильтрацией стоп-слов."""
    tokens: list[str] = []
    for raw in _TOKEN_RE.findall(text.lower()):
        cleaned = raw.strip("-_")
        if len(cleaned) >= 2 and cleaned not in _STOPWORDS and not cleaned.isdigit():
            tokens.append(cleaned)
    return tokens


def compute_tfidf_vectors(notes: list[NoteDoc]) -> dict[str, dict[str, float]]:
    """Вычисляет L2-нормализованные TF-IDF векторы для всех заметок."""
    doc_tokens: dict[str, list[str]] = {
        note.slug: tokenize_text(f"{note.title} {' '.join(note.tags)} {note.plain_text}")
        for note in notes
    }
    doc_freq: Counter[str] = Counter()
    for tokens in doc_tokens.values():
        doc_freq.update(set(tokens))

    total_docs = max(len(notes), 1)
    vectors: dict[str, dict[str, float]] = {}

    for slug, tokens in doc_tokens.items():
        if not tokens:
            vectors[slug] = {}
            continue
        counts = Counter(tokens)
        total_terms = len(tokens)
        raw_vec: dict[str, float] = {}
        for term, count in counts.items():
            tf = count / total_terms
            idf = math.log((1 + total_docs) / (1 + doc_freq[term])) + 1.0
            raw_vec[term] = tf * idf
        norm = math.sqrt(sum(v * v for v in raw_vec.values())) or 1.0
        vectors[slug] = {term: val / norm for term, val in raw_vec.items()}

    return vectors


def cosine_similarity(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
    """Возвращает косинусное сходство двух разреженных L2-нормализованных векторов."""
    if not vec_a or not vec_b:
        return 0.0
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    return sum(val * vec_b[term] for term, val in vec_a.items() if term in vec_b)


def compute_pagerank(
    slugs: list[str],
    directed_edges: list[tuple[str, str]],
    *,
    damping: float = 0.85,
    iterations: int = 25,
) -> dict[str, float]:
    """Вычисляет PageRank для узлов ориентированного графа wikilinks."""
    count = len(slugs)
    if count == 0:
        return {}

    outgoing: dict[str, list[str]] = defaultdict(list)
    incoming: dict[str, list[str]] = defaultdict(list)
    for src, dst in directed_edges:
        if src != dst:
            outgoing[src].append(dst)
            incoming[dst].append(src)

    ranks = {slug: 1.0 / count for slug in slugs}
    base = (1.0 - damping) / count

    for _ in range(iterations):
        sink_sum = sum(ranks[s] for s in slugs if not outgoing[s])
        next_ranks: dict[str, float] = {}
        for slug in slugs:
            inbound = sum(ranks[src] / len(outgoing[src]) for src in incoming[slug])
            next_ranks[slug] = base + damping * (inbound + sink_sum / count)
        ranks = next_ranks

    return ranks


def compute_fruchterman_reingold_layout(
    slugs: list[str],
    edges: list[tuple[str, str]],
    *,
    width: float = 800.0,
    height: float = 520.0,
    padding: float = 72.0,
    iterations: int = 60,
) -> dict[str, tuple[float, float]]:
    """Вычисляет детерминированную 2D-раскладку графа без клиентской физики."""
    count = len(slugs)
    if count == 0:
        return {}
    if count == 1:
        return {slugs[0]: (round(width / 2, 1), round(height / 2, 1))}

    pos: dict[str, list[float]] = {}
    radius = min(width, height) * 0.34
    for idx, slug in enumerate(slugs):
        angle = (2.0 * math.pi * idx) / count
        pos[slug] = [
            width / 2 + radius * math.cos(angle),
            height / 2 + radius * math.sin(angle),
        ]

    area = (width - 2 * padding) * (height - 2 * padding)
    k = math.sqrt(area / count)
    temp = width * 0.14

    for step in range(iterations):
        disp = {slug: [0.0, 0.0] for slug in slugs}
        _apply_repulsion(slugs, pos, disp, k)
        _apply_attraction(edges, pos, disp, k)
        cooling = temp * (1.0 - step / iterations)
        for slug in slugs:
            dx, dy = disp[slug]
            dist = math.hypot(dx, dy) or 1e-6
            step_len = min(dist, max(cooling, 2.0))
            pos[slug][0] = _clamp(pos[slug][0] + (dx / dist) * step_len, padding, width - padding)
            pos[slug][1] = _clamp(pos[slug][1] + (dy / dist) * step_len, padding, height - padding)

    return {slug: (round(coords[0], 1), round(coords[1], 1)) for slug, coords in pos.items()}


def _apply_repulsion(
    slugs: list[str],
    pos: dict[str, list[float]],
    disp: dict[str, list[float]],
    k: float,
) -> None:
    """Добавляет силы отталкивания между всеми парами узлов."""
    for i, slug_a in enumerate(slugs):
        for slug_b in slugs[i + 1 :]:
            dx = pos[slug_a][0] - pos[slug_b][0]
            dy = pos[slug_a][1] - pos[slug_b][1]
            dist = max(math.hypot(dx, dy), 1.0)
            force = (k * k) / dist
            fx, fy = (dx / dist) * force, (dy / dist) * force
            disp[slug_a][0] += fx
            disp[slug_a][1] += fy
            disp[slug_b][0] -= fx
            disp[slug_b][1] -= fy


def _apply_attraction(
    edges: list[tuple[str, str]],
    pos: dict[str, list[float]],
    disp: dict[str, list[float]],
    k: float,
) -> None:
    """Добавляет силы притяжения вдоль рёбер графа."""
    for src, dst in edges:
        if src == dst or src not in pos or dst not in pos:
            continue
        dx = pos[src][0] - pos[dst][0]
        dy = pos[src][1] - pos[dst][1]
        dist = max(math.hypot(dx, dy), 1.0)
        force = (dist * dist) / k
        fx, fy = (dx / dist) * force, (dy / dist) * force
        disp[src][0] -= fx
        disp[src][1] -= fy
        disp[dst][0] += fx
        disp[dst][1] += fy


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def build_vault_graph(
    notes: list[NoteDoc],
    enrichments: dict[str, AiNoteEnrichment],
    *,
    similarity_threshold: float = 0.05,
) -> VaultGraph:
    """Собирает граф знаний с прямыми wikilinks, TF-IDF рекомендациями и раскладкой."""
    target_index, _ = build_target_index(notes)
    direct_pairs: list[tuple[str, str]] = []
    seen_direct: set[tuple[str, str]] = set()
    in_deg: dict[str, int] = defaultdict(int)
    out_deg: dict[str, int] = defaultdict(int)

    for note in notes:
        for raw_target in note.wikilinks:
            target = resolve_wikilink(raw_target, target_index)
            if target and target != note.slug and (note.slug, target) not in seen_direct:
                seen_direct.add((note.slug, target))
                direct_pairs.append((note.slug, target))
                out_deg[note.slug] += 1
                in_deg[target] += 1

    edges: list[GraphEdge] = [
        GraphEdge(source=src, target=dst, kind="wikilink", weight=1.0) for src, dst in direct_pairs
    ]

    vectors = compute_tfidf_vectors(notes)
    suggested_pairs = _suggest_missing_links(notes, vectors, seen_direct, similarity_threshold)
    for src, dst, sim in suggested_pairs:
        edges.append(GraphEdge(source=src, target=dst, kind="suggested", weight=round(sim, 3)))

    slugs = [note.slug for note in notes]
    ranks = compute_pagerank(slugs, direct_pairs)
    all_layout_edges = [*direct_pairs, *((s, d) for s, d, _ in suggested_pairs)]
    coords = compute_fruchterman_reingold_layout(slugs, all_layout_edges)

    nodes: list[GraphNode] = []
    clusters: dict[str, list[str]] = defaultdict(list)
    for note in notes:
        enrich = enrichments.get(note.slug)
        primary_tag = note.tags[0] if note.tags else "general"
        clusters[primary_tag].append(note.slug)
        x_val, y_val = coords.get(note.slug, (400.0, 260.0))
        excerpt = note.plain_text[:240].rstrip() + ("…" if len(note.plain_text) > 240 else "")
        nodes.append(
            GraphNode(
                id=note.slug,
                label=note.title,
                rel_path=note.rel_path,
                tags=note.tags,
                suggested_tags=enrich.suggested_tags if enrich else [],
                in_degree=in_deg[note.slug],
                out_degree=out_deg[note.slug],
                pagerank=round(ranks.get(note.slug, 0.0), 5),
                x=x_val,
                y=y_val,
                summary=enrich.summary if enrich else excerpt,
                word_count=note.word_count,
                headings=note.headings,
                plain_excerpt=excerpt,
            )
        )

    return VaultGraph(nodes=nodes, edges=edges, clusters=dict(sorted(clusters.items())))


def _suggest_missing_links(
    notes: list[NoteDoc],
    vectors: dict[str, dict[str, float]],
    seen_direct: set[tuple[str, str]],
    threshold: float,
) -> list[tuple[str, str, float]]:
    """Предлагает до 2 семантически близких связей на заметку без дублирования wikilinks."""
    undirected_direct = {tuple(sorted((a, b))) for a, b in seen_direct}
    candidates: list[tuple[str, str, float]] = []
    seen_suggested: set[tuple[str, str]] = set()

    for note in notes:
        scored: list[tuple[float, str]] = []
        for other in notes:
            if other.slug == note.slug:
                continue
            pair = (min(note.slug, other.slug), max(note.slug, other.slug))
            if pair in undirected_direct:
                continue
            sim = cosine_similarity(vectors[note.slug], vectors[other.slug])
            if sim >= threshold:
                scored.append((sim, other.slug))
        scored.sort(reverse=True)
        for sim, other_slug in scored[:2]:
            pair = (min(note.slug, other_slug), max(note.slug, other_slug))
            if pair not in seen_suggested:
                seen_suggested.add(pair)
                candidates.append((note.slug, other_slug, sim))

    return candidates
