"""Парсер Markdown-заметок в формате Obsidian (frontmatter, wikilinks, теги)."""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import yaml

from vaultforge.models import NoteDoc

_WIKILINK_RE = re.compile(r"\[\[([^\[\]\n]+)\]\]")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_TAG_RE = re.compile(r"(?<![\w/])#([a-zA-Zа-яА-ЯёЁ0-9][a-zA-Zа-яА-ЯёЁ0-9/_-]{1,40})")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


def slugify_name(name: str) -> str:
    """Преобразует имя заметки или цели ссылки в стабильный slug."""
    cleaned = name.strip().lower().replace("\\", "/")
    if "/" in cleaned:
        cleaned = cleaned.rsplit("/", maxsplit=1)[-1]
    if cleaned.endswith(".md"):
        cleaned = cleaned[:-3]
    cleaned = re.sub(r"[\s_]+", "-", cleaned)
    cleaned = re.sub(r"[^a-z0-9а-яё-]", "", cleaned)
    return re.sub(r"-{2,}", "-", cleaned).strip("-") or "untitled"


def _split_frontmatter(text: str) -> tuple[str | None, str]:
    """Отделяет ведущий YAML-блок `--- ... ---` от тела заметки."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            yaml_block = "\n".join(lines[1:idx])
            body = "\n".join(lines[idx + 1 :])
            return yaml_block, body
    return None, text


def _parse_frontmatter(
    yaml_block: str | None,
    fallback_title: str,
) -> tuple[str, list[str], list[str], str | None, str | None, bool, list[str]]:
    """Разбирает и валидирует поля frontmatter."""
    if yaml_block is None:
        return fallback_title, [], [], None, None, False, ["Отсутствует YAML frontmatter"]

    try:
        loaded = yaml.safe_load(yaml_block)
    except yaml.YAMLError as exc:
        return fallback_title, [], [], None, None, False, [f"Некорректный YAML: {exc}"]

    if loaded is None:
        return fallback_title, [], [], None, None, False, ["Пустой YAML frontmatter"]
    if not isinstance(loaded, dict):
        return fallback_title, [], [], None, None, False, ["Frontmatter должен быть словарём"]

    errors: list[str] = []
    title, title_err = _extract_title(loaded, fallback_title)
    if title_err:
        errors.append(title_err)

    tags, tag_err = _extract_str_list(loaded.get("tags"), "tags")
    if tag_err:
        errors.append(tag_err)

    aliases, alias_err = _extract_str_list(loaded.get("aliases"), "aliases")
    if alias_err:
        errors.append(alias_err)

    created, created_err = _extract_created(loaded.get("created"))
    if created_err:
        errors.append(created_err)

    raw_status = loaded.get("status")
    status = str(raw_status).strip() if raw_status is not None else None
    return title, aliases, tags, created, status, len(errors) == 0, errors


def _extract_title(data: dict[object, object], fallback_title: str) -> tuple[str, str | None]:
    """Извлекает заголовок заметки из frontmatter."""
    raw = data.get("title")
    if raw is None or not str(raw).strip():
        return fallback_title, "Во frontmatter не указан непустой title"
    return str(raw).strip(), None


def _extract_str_list(raw: object, field_name: str) -> tuple[list[str], str | None]:
    """Нормализует строковый или списочный атрибут YAML в список уникальных значений."""
    if raw is None:
        return [], f"Во frontmatter отсутствует поле {field_name}" if field_name == "tags" else None
    if isinstance(raw, str):
        items = [part.strip().lstrip("#") for part in raw.split(",") if part.strip()]
        return list(dict.fromkeys(items)), None
    if isinstance(raw, list):
        items = [str(item).strip().lstrip("#") for item in raw if str(item).strip()]
        return list(dict.fromkeys(items)), None
    return [], f"Поле {field_name} должно быть списком или строкой"


def _extract_created(raw: object) -> tuple[str | None, str | None]:
    """Проверяет дату создания заметки в формате ISO YYYY-MM-DD."""
    if raw is None:
        return None, None
    if isinstance(raw, dt.datetime):
        return raw.date().isoformat(), None
    if isinstance(raw, dt.date):
        return raw.isoformat(), None
    value = str(raw).strip()
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        return value, f"Некорректная дата created '{value}' (ожидается YYYY-MM-DD)"
    return value, None


def _strip_code_fences(body: str) -> tuple[str, bool]:
    """Удаляет fenced code blocks из тела и проверяет парность открытых блоков кода."""
    kept_lines: list[str] = []
    active_marker: str | None = None
    for line in body.splitlines():
        match = _FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            if active_marker is None:
                active_marker = marker
            elif marker == active_marker:
                active_marker = None
            continue
        if active_marker is None:
            kept_lines.append(line)
    return "\n".join(kept_lines), active_marker is not None


def _extract_wikilinks(text_without_fences: str) -> list[str]:
    """Извлекает цели [[wikilink]] без code spans и без суффиксов #section|alias."""
    clean = _INLINE_CODE_RE.sub("", text_without_fences)
    targets: list[str] = []
    for raw_target in _WIKILINK_RE.findall(clean):
        base = raw_target.split("|", maxsplit=1)[0].split("#", maxsplit=1)[0].strip()
        if base:
            targets.append(base)
    return list(dict.fromkeys(targets))


def _extract_inline_tags(text_without_fences: str) -> list[str]:
    """Извлекает inline #теги из текста вне блоков кода и URL-фрагментов."""
    clean = _INLINE_CODE_RE.sub("", text_without_fences)
    clean = re.sub(r"^#{1,6}\s+.*$", "", clean, flags=re.MULTILINE)
    return [tag.lower() for tag in _TAG_RE.findall(clean)]


def _to_plain_text(body: str) -> str:
    """Очищает Markdown-разметку для TF-IDF анализа и короткого превью."""
    text, _ = _strip_code_fences(body)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    text = re.sub(r"^[>#*\-+\d.\s]+", " ", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`~]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_note(path: Path, vault_dir: Path) -> NoteDoc:
    """Читает и разбирает одну Markdown-заметку относительно корня хранилища."""
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    rel_path = path.relative_to(vault_dir).as_posix()
    yaml_block, body = _split_frontmatter(raw)
    fallback_title = path.stem.replace("-", " ").replace("_", " ").strip() or "Untitled"

    title, aliases, fm_tags, created, status, fm_valid, fm_errors = _parse_frontmatter(
        yaml_block,
        fallback_title,
    )
    body_no_fences, has_unclosed_fence = _strip_code_fences(body)
    wikilinks = _extract_wikilinks(body_no_fences)
    inline_tags = _extract_inline_tags(body_no_fences)
    merged_tags = list(dict.fromkeys([*(t.lower() for t in fm_tags), *inline_tags]))
    headings = [m.group(2).strip() for m in _HEADING_RE.finditer(body_no_fences)]
    plain_text = _to_plain_text(body)
    word_count = len(re.findall(r"[a-zA-Zа-яА-ЯёЁ0-9_-]+", plain_text))
    content_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    return NoteDoc(
        slug=slugify_name(path.stem),
        rel_path=rel_path,
        title=title,
        aliases=aliases,
        tags=merged_tags,
        created=created,
        status=status,
        headings=headings,
        wikilinks=wikilinks,
        word_count=word_count,
        content_hash=content_hash,
        plain_text=plain_text,
        raw_markdown=raw,
        has_unclosed_fence=has_unclosed_fence,
        frontmatter_valid=fm_valid,
        frontmatter_errors=fm_errors,
    )


def load_vault(vault_dir: Path) -> list[NoteDoc]:
    """Загружает и сортирует все Markdown-файлы из каталога базы знаний."""
    if not vault_dir.exists() or not vault_dir.is_dir():
        raise FileNotFoundError(f"Каталог хранилища не найден: {vault_dir}")
    paths = sorted(
        (p for p in vault_dir.rglob("*.md") if not any(part.startswith(".") for part in p.parts)),
        key=lambda p: p.relative_to(vault_dir).as_posix(),
    )
    return [parse_note(path, vault_dir) for path in paths]
