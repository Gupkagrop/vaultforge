"""Модульные тесты аудитора целостности хранилища и генератора REPORT.md."""

from __future__ import annotations

from pathlib import Path

from vaultforge.audit import (
    audit_vault,
    build_target_index,
    format_report_markdown,
    resolve_wikilink,
)
from vaultforge.cache import build_deterministic_enrichment, build_deterministic_synthesis
from vaultforge.graph import build_vault_graph
from vaultforge.models import BuildManifest, NoteDoc
from vaultforge.parser import load_vault


def _create_note(path: Path, body: str) -> None:
    """Записывает тестовую заметку в каталог tmp_path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _clean_note_body(
    title: str,
    tags: list[str],
    body_text: str,
    aliases: list[str] | None = None,
) -> str:
    """Формирует корректный Markdown с валидным YAML frontmatter."""
    tag_lines = "\n".join(f"  - {t}" for t in tags)
    alias_block = ""
    if aliases:
        alias_lines = "\n".join(f"  - {a}" for a in aliases)
        alias_block = f"aliases:\n{alias_lines}\n"
    return (
        f"---\n"
        f'title: "{title}"\n'
        f"tags:\n{tag_lines}\n"
        f"{alias_block}"
        f'created: "2026-11-28"\n'
        f"status: published\n"
        f"---\n\n"
        f"{body_text}\n"
    )


def test_target_index_resolves_slug_title_and_alias(tmp_path: Path) -> None:
    """Проверяет разрешение wikilink по slug, заголовку и псевдониму заметки."""
    _create_note(
        tmp_path / "hub.md",
        _clean_note_body(
            "Архитектурный хаб",
            ["hub"],
            "Достаточно длинный инженерный текст о связях в системе знаний. [[Service Mesh]] "
            "обеспечивает маршрутизацию и телеметрию потоков.",
        ),
    )
    _create_note(
        tmp_path / "network-layer.md",
        _clean_note_body(
            "Сетевой уровень TLS",
            ["tls"],
            "Подробное описание корневых сертификатов и обратных ссылок на "
            "[[Архитектурный хаб]]. Минимум пятнадцать слов для порога объёма.",
            aliases=["Service Mesh"],
        ),
    )

    notes = load_vault(tmp_path)
    index, issues = build_target_index(notes)

    assert issues == []
    assert resolve_wikilink("hub", index) == "hub"
    assert resolve_wikilink("Архитектурный хаб", index) == "hub"
    assert resolve_wikilink("Service Mesh", index) == "network-layer"

    report = audit_vault(str(tmp_path), notes, fail_on_warnings=True)
    assert report.passed is True
    assert report.health_score == 100
    assert report.broken_links == 0
    assert report.orphan_notes == 0


def test_audit_detects_broken_wikilink_and_penalizes_score(tmp_path: Path) -> None:
    """Проверяет регистрацию BROKEN_WIKILINK и снижение health_score на 12 баллов."""
    _create_note(
        tmp_path / "alpha.md",
        _clean_note_body(
            "Alpha Note",
            ["core"],
            "Первая заметка ссылается на [[beta]] и несуществующую [[missing-target]] "
            "с достаточным количеством слов для исключения предупреждения о длине.",
        ),
    )
    _create_note(
        tmp_path / "beta.md",
        _clean_note_body(
            "Beta Note",
            ["core"],
            "Вторая заметка содержит валидный текст достаточного объёма, чтобы не срабатывал "
            "информационный индикатор слишком короткой заметки в аудите.",
        ),
    )

    notes = load_vault(tmp_path)
    report = audit_vault(str(tmp_path), notes)

    assert report.passed is False
    assert report.broken_links == 1
    assert report.health_score == 88
    assert any(
        issue.code == "BROKEN_WIKILINK" and issue.target == "missing-target"
        for issue in report.issues
    )


def test_audit_detects_orphan_note_and_respects_fail_on_warnings(tmp_path: Path) -> None:
    """Проверяет ORPHAN_NOTE в хранилище из нескольких заметок и флаг fail_on_warnings."""
    _create_note(
        tmp_path / "hub.md",
        _clean_note_body(
            "Central Hub",
            ["hub"],
            "Центральный узел ссылается на [[leaf]] и содержит развернутый комментарий "
            "по архитектуре связей в базе знаний проекта.",
        ),
    )
    _create_note(
        tmp_path / "leaf.md",
        _clean_note_body(
            "Connected Leaf",
            ["leaf"],
            "Связанный лист не имеет исходящих ссылок, но принимает входящую ссылку из хаба "
            "и имеет достаточный объём текста для чистого аудита.",
        ),
    )
    _create_note(
        tmp_path / "island.md",
        _clean_note_body(
            "Isolated Island",
            ["orphan"],
            "Полностью изолированная заметка без входящих и исходящих ссылок на другие документы "
            "со значимым объёмом технического текста.",
        ),
    )

    notes = load_vault(tmp_path)
    lenient = audit_vault(str(tmp_path), notes, fail_on_warnings=False)
    strict = audit_vault(str(tmp_path), notes, fail_on_warnings=True)

    assert lenient.orphan_notes == 1
    assert lenient.health_score == 96
    assert lenient.passed is True
    assert strict.passed is False
    assert any(
        issue.code == "ORPHAN_NOTE" and issue.note_path == "island.md" for issue in strict.issues
    )


def test_audit_single_note_vault_does_not_flag_orphan(tmp_path: Path) -> None:
    """Убеждается, что единственная заметка в хранилище не помечается как ORPHAN_NOTE."""
    _create_note(
        tmp_path / "solo.md",
        _clean_note_body(
            "Solo Note",
            ["solo"],
            "Одиночная заметка в новом хранилище содержит более пятнадцати осмысленных слов "
            "для проверки отсутствия ложного предупреждения.",
        ),
    )

    notes = load_vault(tmp_path)
    report = audit_vault(str(tmp_path), notes, fail_on_warnings=True)
    assert report.orphan_notes == 0
    assert report.passed is True
    assert report.health_score == 100


def test_audit_detects_duplicate_title_and_unclosed_code_fence(tmp_path: Path) -> None:
    """Проверяет ошибки DUPLICATE_TITLE и UNCLOSED_CODE_FENCE при строгом аудите."""
    _create_note(
        tmp_path / "first.md",
        _clean_note_body(
            "Общий заголовок",
            ["dup"],
            "Первая заметка ссылается на [[second]] и имеет корректно закрытый блок кода в тексте.",
        ),
    )
    _create_note(
        tmp_path / "second.md",
        _clean_note_body(
            "Общий заголовок",
            ["dup"],
            "Вторая заметка ссылается на [[first]] и оставляет открытый код:\n```python\nx = 1",
        ),
    )

    notes = load_vault(tmp_path)
    report = audit_vault(str(tmp_path), notes)
    codes = {issue.code for issue in report.issues}

    assert report.passed is False
    assert "DUPLICATE_TITLE" in codes
    assert "UNCLOSED_CODE_FENCE" in codes
    assert report.health_score == 76


def test_audit_frontmatter_errors_and_markdown_report(tmp_path: Path) -> None:
    """Проверяет классификацию FRONTMATTER_INVALID/INCOMPLETE, THIN_NOTE и формат REPORT.md."""
    _create_note(tmp_path / "broken-fm.md", "---\ntitle: [broken\n---\nМало слов.")
    _create_note(
        tmp_path / "valid-note.md",
        _clean_note_body(
            "Valid Anchor",
            ["ci"],
            "Полноценная заметка описывает архитектуру проверок, кэширования и графа связей. "
            "Она содержит достаточно слов и явную ссылку на [[broken-fm]].",
        ),
    )

    notes: list[NoteDoc] = load_vault(tmp_path)
    report = audit_vault(str(tmp_path), notes, fail_on_warnings=True)
    codes = {issue.code for issue in report.issues}
    assert "FRONTMATTER_INVALID" in codes
    assert "THIN_NOTE" in codes
    assert report.passed is False

    enrichments = {note.slug: build_deterministic_enrichment(note) for note in notes}
    graph = build_vault_graph(notes, enrichments)
    synthesis = build_deterministic_synthesis(notes, report, "fp-test")
    manifest = BuildManifest(
        generated_at="2026-11-28 12:00:00 UTC",
        ai_mode="deterministic",
        ai_provider_summary="deterministic offline NLP",
        vault_synthesis=synthesis.synthesis,
        note_count=len(notes),
        flashcard_count=2,
        health_score=report.health_score,
        cache_hits=0,
        cache_misses=0,
        live_calls=0,
        total_tokens=0,
        audit_passed=report.passed,
    )
    md = format_report_markdown(report, graph, manifest)
    assert "# VaultForge Knowledge Base Report" in md
    assert "`FAIL`" in md
    assert "FRONTMATTER_INVALID" in md
