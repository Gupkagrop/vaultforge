"""Аудитор целостности Obsidian-хранилища и генератор отчёта REPORT.md."""

from __future__ import annotations

from collections import defaultdict

from vaultforge.models import (
    AuditIssue,
    AuditReport,
    AuditSeverity,
    BuildManifest,
    NoteDoc,
    VaultGraph,
)
from vaultforge.parser import slugify_name


def build_target_index(notes: list[NoteDoc]) -> tuple[dict[str, str], list[AuditIssue]]:
    """Строит индекс целей ссылок (slug, stem, title, aliases) и выявляет дубликаты."""
    index: dict[str, str] = {}
    issues: list[AuditIssue] = []
    seen_titles: dict[str, str] = {}

    for note in notes:
        stem_key = slugify_name(note.rel_path.rsplit(".", maxsplit=1)[0])
        title_key = slugify_name(note.title)

        if title_key in seen_titles and seen_titles[title_key] != note.slug:
            issues.append(
                AuditIssue(
                    code="DUPLICATE_TITLE",
                    severity="error",
                    note_path=note.rel_path,
                    message=(
                        f"Конфликт заголовка '{note.title}' с заметкой '{seen_titles[title_key]}'"
                    ),
                )
            )
        else:
            seen_titles[title_key] = note.slug

        candidates = [note.slug, stem_key, title_key, *(slugify_name(a) for a in note.aliases)]
        for key in candidates:
            if key and key not in index:
                index[key] = note.slug
    return index, issues


def resolve_wikilink(target: str, target_index: dict[str, str]) -> str | None:
    """Ищет целевой slug заметки для строки из [[wikilink]]."""
    return target_index.get(slugify_name(target))


def audit_vault(
    vault_dir: str,
    notes: list[NoteDoc],
    *,
    fail_on_warnings: bool = False,
) -> AuditReport:
    """Выполняет комплексную проверку структуры, frontmatter, ссылок и связности заметок."""
    target_index, issues = build_target_index(notes)
    in_degree: dict[str, int] = defaultdict(int)
    out_degree: dict[str, int] = defaultdict(int)
    total_links = 0
    broken_links = 0

    for note in notes:
        _collect_note_structure_issues(note, issues)
        for target in note.wikilinks:
            total_links += 1
            resolved = resolve_wikilink(target, target_index)
            if resolved is None:
                broken_links += 1
                issues.append(
                    AuditIssue(
                        code="BROKEN_WIKILINK",
                        severity="error",
                        note_path=note.rel_path,
                        target=target,
                        message=f"Битая ссылка [[{target}]]: целевая заметка не найдена",
                    )
                )
            elif resolved != note.slug:
                out_degree[note.slug] += 1
                in_degree[resolved] += 1

    orphan_notes = 0
    if len(notes) > 1:
        for note in notes:
            if in_degree[note.slug] == 0 and out_degree[note.slug] == 0:
                orphan_notes += 1
                issues.append(
                    AuditIssue(
                        code="ORPHAN_NOTE",
                        severity="warning",
                        note_path=note.rel_path,
                        message="Изолированная заметка: нет входящих и исходящих wikilinks",
                    )
                )

    errors_count = sum(1 for item in issues if item.severity == "error")
    warnings_count = sum(1 for item in issues if item.severity == "warning")
    health_score = max(0, min(100, 100 - errors_count * 12 - warnings_count * 4))
    passed = errors_count == 0 and (not fail_on_warnings or warnings_count == 0)

    return AuditReport(
        vault_dir=vault_dir,
        total_notes=len(notes),
        total_links=total_links,
        broken_links=broken_links,
        orphan_notes=orphan_notes,
        health_score=health_score,
        passed=passed,
        issues=issues,
    )


def _collect_note_structure_issues(note: NoteDoc, issues: list[AuditIssue]) -> None:
    """Добавляет замечания по синтаксису Markdown и frontmatter для одной заметки."""
    if note.has_unclosed_fence:
        issues.append(
            AuditIssue(
                code="UNCLOSED_CODE_FENCE",
                severity="error",
                note_path=note.rel_path,
                message="Обнаружен незакрытый блок кода (``` или ~~~)",
            )
        )
    for err in note.frontmatter_errors:
        severity: AuditSeverity = (
            "error" if "Некорректный YAML" in err or "словарём" in err else "warning"
        )
        issues.append(
            AuditIssue(
                code="FRONTMATTER_INVALID" if severity == "error" else "FRONTMATTER_INCOMPLETE",
                severity=severity,
                note_path=note.rel_path,
                message=err,
            )
        )
    if note.word_count < 15:
        issues.append(
            AuditIssue(
                code="THIN_NOTE",
                severity="info",
                note_path=note.rel_path,
                message=f"Короткая заметка ({note.word_count} слов)",
            )
        )


def format_report_markdown(
    report: AuditReport,
    graph: VaultGraph,
    manifest: BuildManifest,
) -> str:
    """Формирует человекочитаемый Markdown-отчёт для артефактов CI и Step Summary."""
    top_hubs = sorted(graph.nodes, key=lambda n: n.pagerank, reverse=True)[:5]
    suggested = [edge for edge in graph.edges if edge.kind == "suggested"][:8]
    status_badge = "PASS" if report.passed else "FAIL"

    lines = [
        "# VaultForge Knowledge Base Report",
        "",
        f"- **Статус аудита:** `{status_badge}` (Health Score: **{report.health_score}/100**)",
        f"- **Заметок / Wikilinks / Битых ссылок / Сирот:** {report.total_notes} / "
        f"{report.total_links} / {report.broken_links} / {report.orphan_notes}",
        f"- **Режим ИИ:** `{manifest.ai_mode}` ({manifest.ai_provider_summary})",
        f"- **Кэш / Запросы / Токены:** hits={manifest.cache_hits}, "
        f"misses={manifest.cache_misses}, "
        f"live_calls={manifest.live_calls}, total_tokens={manifest.total_tokens}",
        "",
        "## Синтез базы знаний",
        "",
        manifest.vault_synthesis or "Нет данных синтеза.",
        "",
        "## Ключевые хабы (PageRank)",
        "",
        "| Заметка | Входящие | Исходящие | PageRank | Теги |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for node in top_hubs:
        tags_str = ", ".join(f"`#{t}`" for t in node.tags[:4]) or "—"
        lines.append(
            f"| {node.label} | {node.in_degree} | {node.out_degree} | "
            f"{node.pagerank:.4f} | {tags_str} |"
        )

    if suggested:
        lines.extend(["", "## Рекомендованные скрытые связи (TF-IDF Cosine)", ""])
        for edge in suggested:
            lines.append(f"- `{edge.source}` ↔ `{edge.target}` (сходство `{edge.weight:.2f}`)")

    if report.issues:
        lines.extend(["", "## Замечания аудита", ""])
        for issue in report.issues:
            lines.append(
                f"- **[{issue.severity.upper()}]** `{issue.code}` в `{issue.note_path}`: "
                f"{issue.message}"
            )
    else:
        lines.extend(["", "## Замечания аудита", "", "- Ошибок и предупреждений не обнаружено."])

    return "\n".join(lines) + "\n"
