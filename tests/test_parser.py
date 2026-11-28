"""Модульные тесты парсера Markdown/Obsidian-заметок VaultForge."""

from __future__ import annotations

from pathlib import Path

import pytest

from vaultforge.parser import load_vault, parse_note, slugify_name


def _write_note(path: Path, content: str) -> Path:
    """Создаёт файл заметки с нормализованными переводами строк LF."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_slugify_name_normalizes_paths_cyrillic_and_punctuation() -> None:
    """Проверяет нормализацию имён файлов, путей, кириллицы и пустых строк."""
    assert slugify_name("folder/sub/My Note_01.md") == "my-note-01"
    assert slugify_name("  Архитектура   VaultForge.md ") == "архитектура-vaultforge"
    assert slugify_name("A---B__C") == "a-b-c"
    assert slugify_name("!!!///...") == "untitled"


def test_parse_note_extracts_frontmatter_links_tags_and_hash(tmp_path: Path) -> None:
    """Проверяет полный разбор корректной заметки, включая wikilinks и хэш SHA-256."""
    note_lf = _write_note(
        tmp_path / "notes" / "alpha-guide.md",
        """---
title: "Руководство по Alpha"
tags:
  - "#Architecture"
  - python
aliases: "Alpha Alias, Второй псевдоним"
created: 2026-11-28
status: published
---

# Заголовок H1

Смотри [[beta-note|Бета]], [[gamma-note#Раздел]] и дубликат [[beta-note]].
Игнорировать `[[inline-ignored]]` и `#inline-code-tag`.
Реальный тег #Knowledge_Graph в тексте.

```python
# [[fenced-ignored]]
tag_text = "#fenced-tag"
```

## Второй раздел

Короткий инженерный абзац для расчёта слов.
""",
    )
    note_crlf = tmp_path / "notes" / "alpha-crlf.md"
    note_crlf.write_bytes(note_lf.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))

    doc = parse_note(note_lf, tmp_path)
    doc_crlf = parse_note(note_crlf, tmp_path)

    assert doc.slug == "alpha-guide"
    assert doc.rel_path == "notes/alpha-guide.md"
    assert doc.title == "Руководство по Alpha"
    assert doc.aliases == ["Alpha Alias", "Второй псевдоним"]
    assert doc.tags == ["architecture", "python", "knowledge_graph"]
    assert doc.created == "2026-11-28"
    assert doc.status == "published"
    assert doc.headings == ["Заголовок H1", "Второй раздел"]
    assert doc.wikilinks == ["beta-note", "gamma-note"]
    assert doc.has_unclosed_fence is False
    assert doc.frontmatter_valid is True
    assert doc.frontmatter_errors == []
    assert doc.word_count >= 12
    assert doc.content_hash == doc_crlf.content_hash


def test_parse_note_detects_frontmatter_and_fence_errors(tmp_path: Path) -> None:
    """Проверяет выявление битого/пустого frontmatter и незакрытых блоков кода."""
    no_fm = _write_note(tmp_path / "plain-note.md", "# Без frontmatter\n\nПростой текст.")
    bad_yaml = _write_note(
        tmp_path / "bad-yaml.md",
        "---\ntitle: [unclosed\n---\nТекст заметки.",
    )
    list_yaml = _write_note(
        tmp_path / "list-yaml.md",
        "---\n- item1\n- item2\n---\nТекст.",
    )
    incomplete = _write_note(
        tmp_path / "incomplete-note.md",
        "---\ncreated: 28-11-2026\n---\n```python\nprint('oops')\n",
    )

    doc_no_fm = parse_note(no_fm, tmp_path)
    assert doc_no_fm.frontmatter_valid is False
    assert doc_no_fm.title == "plain note"
    assert "Отсутствует YAML frontmatter" in doc_no_fm.frontmatter_errors

    doc_bad_yaml = parse_note(bad_yaml, tmp_path)
    assert doc_bad_yaml.frontmatter_valid is False
    assert any("Некорректный YAML" in err for err in doc_bad_yaml.frontmatter_errors)

    doc_list_yaml = parse_note(list_yaml, tmp_path)
    assert doc_list_yaml.frontmatter_valid is False
    assert any("словарём" in err for err in doc_list_yaml.frontmatter_errors)

    doc_incomplete = parse_note(incomplete, tmp_path)
    assert doc_incomplete.frontmatter_valid is False
    assert doc_incomplete.has_unclosed_fence is True
    assert len(doc_incomplete.frontmatter_errors) == 3


def test_load_vault_skips_hidden_dirs_and_raises_for_missing_dir(tmp_path: Path) -> None:
    """Проверяет сортировку заметок, пропуск скрытых каталогов и ошибку при отсутствии папки."""
    _write_note(
        tmp_path / "b-second.md",
        "---\ntitle: Second\ntags: [test]\n---\nСодержимое второй заметки.",
    )
    _write_note(
        tmp_path / "a-first.md",
        "---\ntitle: First\ntags: [test]\n---\nСодержимое первой заметки.",
    )
    _write_note(
        tmp_path / ".obsidian" / "secret.md",
        "---\ntitle: Hidden\ntags: [test]\n---\nСкрытая заметка.",
    )

    loaded = load_vault(tmp_path)
    assert [note.rel_path for note in loaded] == ["a-first.md", "b-second.md"]

    with pytest.raises(FileNotFoundError):
        load_vault(tmp_path / "missing-vault")
