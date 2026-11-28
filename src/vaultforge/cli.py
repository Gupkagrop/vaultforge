"""CLI-интерфейс VaultForge для аудита, обогащения через GigaChat и сборки портала."""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import sys
from pathlib import Path

from vaultforge.audit import audit_vault, format_report_markdown
from vaultforge.cache import (
    PROMPT_VERSION,
    CacheValidationError,
    compute_vault_fingerprint,
    load_cache,
)
from vaultforge.gigachat import GigaChatError, PipelineResult, resolve_enrichments
from vaultforge.graph import build_vault_graph
from vaultforge.models import AiMode, BuildManifest, Flashcard, NoteDoc
from vaultforge.parser import load_vault
from vaultforge.site_builder import build_portal_site


def _build_parser() -> argparse.ArgumentParser:
    """Создаёт парсер подкоманд CLI и настраивает детерминированные флаги."""
    parser = argparse.ArgumentParser(
        prog="vaultforge",
        description=(
            "Аудит Markdown/Obsidian-базы знаний, граф связей и однопоточный GigaChat-конвейер."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    audit_cmd = sub.add_parser("audit", help="Проверить целостность заметок и wikilinks.")
    audit_cmd.add_argument("--vault", type=Path, default=Path("vault"))
    audit_cmd.add_argument("--fail-on-warnings", action="store_true")
    audit_cmd.add_argument("--json-out", type=Path, default=None)

    verify_cmd = sub.add_parser("verify-cache", help="Проверить актуальность data/ai_cache.json.")
    verify_cmd.add_argument("--vault", type=Path, default=Path("vault"))
    verify_cmd.add_argument("--cache", type=Path, default=Path("data/ai_cache.json"))

    enrich_cmd = sub.add_parser(
        "enrich", help="Обновить кэш обогащений (live GigaChat или deterministic)."
    )
    enrich_cmd.add_argument("--vault", type=Path, default=Path("vault"))
    enrich_cmd.add_argument("--cache", type=Path, default=Path("data/ai_cache.json"))
    enrich_cmd.add_argument("--ai-mode", choices=("live", "deterministic"), default="live")
    enrich_cmd.add_argument(
        "--refresh-slug",
        action="append",
        default=[],
        help="Slug заметки для принудительного переобогащения в live-режиме.",
    )

    build_cmd = sub.add_parser("build", help="Собрать отчёт, JSON-артефакты и статический портал.")
    build_cmd.add_argument("--vault", type=Path, default=Path("vault"))
    build_cmd.add_argument("--out", type=Path, default=Path("dist"))
    build_cmd.add_argument("--cache", type=Path, default=Path("data/ai_cache.json"))
    build_cmd.add_argument(
        "--ai-mode", choices=("cached", "deterministic", "live"), default="cached"
    )
    build_cmd.add_argument("--strict-audit", action="store_true")
    build_cmd.add_argument("--fail-on-warnings", action="store_true")
    build_cmd.add_argument("--non-strict-cache", action="store_true")
    build_cmd.add_argument("--similarity-threshold", type=float, default=0.05)

    return parser


def _cmd_audit(args: argparse.Namespace) -> int:
    """Выполняет аудит хранилища и печатает диагностику в stdout."""
    notes = load_vault(args.vault)
    report = audit_vault(str(args.vault), notes, fail_on_warnings=args.fail_on_warnings)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")

    print(
        f"[audit] notes={report.total_notes} links={report.total_links} "
        f"broken={report.broken_links} orphans={report.orphan_notes} "
        f"health={report.health_score}/100 passed={report.passed}"
    )
    for issue in report.issues:
        print(f"  - [{issue.severity.upper()}] {issue.code} ({issue.note_path}): {issue.message}")
    return 0 if report.passed else 1


def _cmd_verify_cache(args: argparse.Namespace) -> int:
    """Проверяет совпадение SHA-256 всех заметок и синтеза относительно кэша."""
    notes = load_vault(args.vault)
    store = load_cache(args.cache)
    fingerprint = compute_vault_fingerprint(notes)
    missing = [
        n.slug
        for n in notes
        if n.slug not in store.notes
        or store.notes[n.slug].content_hash != n.content_hash
        or store.notes[n.slug].prompt_version != PROMPT_VERSION
    ]
    syn_missing = fingerprint not in store.synthesis
    print(
        f"[verify-cache] notes={len(notes)} cache={args.cache} "
        f"stale_notes={len(missing)} synthesis_missing={syn_missing}"
    )
    if missing or syn_missing:
        if missing:
            print(f"  Устаревшие/отсутствующие заметки: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


def _cmd_enrich(args: argparse.Namespace) -> int:
    """Обогащает базу знаний и сохраняет результаты в JSON-кэш."""
    from vaultforge.cache import save_cache
    from vaultforge.models import AiCacheStore

    notes = load_vault(args.vault)
    report = audit_vault(str(args.vault), notes)
    mode: AiMode = args.ai_mode
    refresh_slugs: set[str] | None = {str(slug) for slug in args.refresh_slug} or None
    result = asyncio.run(
        resolve_enrichments(
            notes,
            report,
            ai_mode=mode,
            cache_path=args.cache,
            strict_cache=False,
            refresh_slugs=refresh_slugs,
        )
    )
    if mode == "deterministic":
        fingerprint = compute_vault_fingerprint(notes)
        store = AiCacheStore(
            notes=result.enrichments,
            synthesis={fingerprint: result.synthesis},
        )
        save_cache(args.cache, store)

    print(
        f"[enrich] mode={mode} hits={result.cache_hits} misses={result.cache_misses} "
        f"live_calls={result.live_calls} tokens={result.total_tokens}"
    )
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    """Запускает полный конвейер: парсинг -> аудит -> граф -> ИИ-обогащение -> портал."""
    notes = load_vault(args.vault)
    report = audit_vault(str(args.vault), notes, fail_on_warnings=args.fail_on_warnings)
    if args.strict_audit and not report.passed:
        print(
            f"[build] STRICT AUDIT FAILED (health={report.health_score}/100, "
            f"broken={report.broken_links}, issues={len(report.issues)})",
            file=sys.stderr,
        )
        for issue in report.issues:
            prefix = f"  - [{issue.severity.upper()}] {issue.code}"
            print(f"{prefix} ({issue.note_path}): {issue.message}", file=sys.stderr)
        return 1

    ai_mode: AiMode = args.ai_mode
    result: PipelineResult = asyncio.run(
        resolve_enrichments(
            notes,
            report,
            ai_mode=ai_mode,
            cache_path=args.cache,
            strict_cache=not args.non_strict_cache,
        )
    )
    similarity_threshold: float = args.similarity_threshold
    graph = build_vault_graph(
        notes,
        result.enrichments,
        similarity_threshold=similarity_threshold,
    )
    flashcards = _collect_flashcards(notes, result)

    manifest = BuildManifest(
        generated_at=dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
        ai_mode=ai_mode,
        ai_provider_summary=result.provider_summary,
        vault_synthesis=result.synthesis.synthesis,
        note_count=len(notes),
        flashcard_count=len(flashcards),
        health_score=report.health_score,
        cache_hits=result.cache_hits,
        cache_misses=result.cache_misses,
        live_calls=result.live_calls,
        total_tokens=result.total_tokens,
        audit_passed=report.passed,
    )

    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "audit.json").write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (out_dir / "graph.json").write_text(graph.model_dump_json(indent=2) + "\n", encoding="utf-8")
    (out_dir / "flashcards.json").write_text(
        json.dumps([c.model_dump(mode="json") for c in flashcards], ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    (out_dir / "build_manifest.json").write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "REPORT.md").write_text(
        format_report_markdown(report, graph, manifest), encoding="utf-8"
    )
    build_portal_site(
        out_dir / "site", graph=graph, audit=report, flashcards=flashcards, manifest=manifest
    )

    print(
        f"[build] out={out_dir} notes={len(notes)} flashcards={len(flashcards)} "
        f"health={report.health_score}/100 mode={ai_mode} hits={result.cache_hits} "
        f"live_calls={result.live_calls} tokens={result.total_tokens}"
    )
    return 0


def _collect_flashcards(notes: list[NoteDoc], result: PipelineResult) -> list[Flashcard]:
    """Собирает плоский список карточек повторения из обогащений заметок."""
    cards: list[Flashcard] = []
    for note in notes:
        enrich = result.enrichments.get(note.slug)
        if enrich is None:
            continue
        for idx, draft in enumerate(enrich.flashcards, start=1):
            cards.append(
                Flashcard(
                    id=f"{note.slug}-{idx}",
                    note_slug=note.slug,
                    note_title=note.title,
                    question=draft.question,
                    answer=draft.answer,
                    source=enrich.provider,
                )
            )
    return cards


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI VaultForge."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            return _cmd_audit(args)
        if args.command == "verify-cache":
            return _cmd_verify_cache(args)
        if args.command == "enrich":
            return _cmd_enrich(args)
        if args.command == "build":
            return _cmd_build(args)
    except (FileNotFoundError, CacheValidationError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    except GigaChatError as exc:
        print(f"[gigachat-error] {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
