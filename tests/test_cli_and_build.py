"""Интеграционные тесты CLI VaultForge и генерации статического веб-портала."""

from __future__ import annotations

import json
import re
from pathlib import Path

from vaultforge.cli import main as cli_main
from vaultforge.models import AuditReport, BuildManifest, VaultGraph


def _write_vault_fixture(vault_dir: Path, *, include_broken_link: bool = False) -> None:
    """Создаёт небольшое связанное хранилище заметок в tmp_path."""
    vault_dir.mkdir(parents=True, exist_ok=True)
    extra = " и [[broken-target]]" if include_broken_link else ""
    (vault_dir / "hub.md").write_text(
        f"""---
title: "Hub Note"
tags:
  - architecture
  - cli
created: "2026-11-28"
status: published
---

# Hub Note

Эта заметка описывает архитектуру конвейера и ссылается на [[worker]]{extra} и [[xss-note]].
Достаточно слов для исключения информационных предупреждений при аудите базы знаний.
""",
        encoding="utf-8",
    )
    (vault_dir / "worker.md").write_text(
        """---
title: "Worker Note"
tags:
  - concurrency
created: "2026-11-28"
status: published
---

# Worker Note

Очередь SingleFlightQueue обеспечивает последовательные вызовы GigaChat-Pro и ссылку на [[hub]].
Содержит достаточно технического текста для стабильного TF-IDF вектора.
""",
        encoding="utf-8",
    )
    (vault_dir / "xss-note.md").write_text(
        """---
title: "Safety Note"
tags:
  - security
created: "2026-11-28"
status: published
---

# Safety Note

Экранирование закрывающего тега </script> в встроенном JSON портала и ссылка на [[hub]].
Текст также включает дополнительные инженерные сведения про статический сайт.
""",
        encoding="utf-8",
    )


def test_cli_audit_returns_exit_code_1_on_broken_or_orphan_notes(tmp_path: Path) -> None:
    """Проверяет код 1 для audit при битой ссылке и при сироте с --fail-on-warnings."""
    broken_vault = tmp_path / "broken_vault"
    _write_vault_fixture(broken_vault, include_broken_link=True)
    json_out = tmp_path / "audit.json"

    code_broken = cli_main(["audit", "--vault", str(broken_vault), "--json-out", str(json_out)])
    assert code_broken == 1
    parsed = AuditReport.model_validate_json(json_out.read_text(encoding="utf-8"))
    assert parsed.passed is False
    assert parsed.broken_links == 1

    orphan_vault = tmp_path / "orphan_vault"
    _write_vault_fixture(orphan_vault, include_broken_link=False)
    (orphan_vault / "orphan.md").write_text(
        """---
title: "Orphan Note"
tags:
  - misc
created: "2026-11-28"
status: draft
---

Изолированная заметка без входящих и исходящих ссылок, но с достаточным числом слов.
""",
        encoding="utf-8",
    )
    assert cli_main(["audit", "--vault", str(orphan_vault)]) == 0
    assert cli_main(["audit", "--vault", str(orphan_vault), "--fail-on-warnings"]) == 1


def test_cli_verify_cache_detects_missing_and_stale_cache(tmp_path: Path) -> None:
    """Проверяет verify-cache (код 1 при отсутствии/устаревании кэша и 0 после enrich)."""
    vault_dir = tmp_path / "vault"
    cache_path = tmp_path / "data" / "ai_cache.json"
    _write_vault_fixture(vault_dir)

    assert cli_main(["verify-cache", "--vault", str(vault_dir), "--cache", str(cache_path)]) == 1
    assert (
        cli_main(
            [
                "enrich",
                "--vault",
                str(vault_dir),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "deterministic",
            ]
        )
        == 0
    )
    assert cli_main(["verify-cache", "--vault", str(vault_dir), "--cache", str(cache_path)]) == 0

    (vault_dir / "worker.md").write_text(
        (vault_dir / "worker.md").read_text(encoding="utf-8") + "\nИзменение текста.\n",
        encoding="utf-8",
    )
    assert cli_main(["verify-cache", "--vault", str(vault_dir), "--cache", str(cache_path)]) == 1


def test_cli_build_deterministic_cached_and_strict_audit_failure(tmp_path: Path) -> None:
    """Проверяет сборку dist/ в режимах deterministic и cached, HTML/JSON и strict-audit."""
    broken_vault = tmp_path / "broken_vault"
    _write_vault_fixture(broken_vault, include_broken_link=True)
    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(broken_vault),
                "--out",
                str(tmp_path / "broken_dist"),
                "--ai-mode",
                "deterministic",
                "--strict-audit",
            ]
        )
        == 1
    )

    vault_dir = tmp_path / "clean_vault"
    _write_vault_fixture(vault_dir)
    cache_path = tmp_path / "ai_cache.json"
    det_dist = tmp_path / "dist_det"
    cached_dist = tmp_path / "dist_cached"

    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(vault_dir),
                "--out",
                str(det_dist),
                "--ai-mode",
                "deterministic",
                "--strict-audit",
                "--fail-on-warnings",
            ]
        )
        == 0
    )

    assert (
        cli_main(
            [
                "enrich",
                "--vault",
                str(vault_dir),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "deterministic",
            ]
        )
        == 0
    )
    assert (
        cli_main(
            [
                "build",
                "--vault",
                str(vault_dir),
                "--out",
                str(cached_dist),
                "--cache",
                str(cache_path),
                "--ai-mode",
                "cached",
                "--strict-audit",
                "--fail-on-warnings",
            ]
        )
        == 0
    )

    expected_files = [
        cached_dist / "audit.json",
        cached_dist / "graph.json",
        cached_dist / "flashcards.json",
        cached_dist / "build_manifest.json",
        cached_dist / "REPORT.md",
        cached_dist / "site" / "index.html",
        cached_dist / "site" / "styles.css",
        cached_dist / "site" / "app.js",
    ]
    for path in expected_files:
        assert path.exists() and path.stat().st_size > 0

    audit_obj = AuditReport.model_validate_json(
        (cached_dist / "audit.json").read_text(encoding="utf-8")
    )
    graph_obj = VaultGraph.model_validate_json(
        (cached_dist / "graph.json").read_text(encoding="utf-8")
    )
    manifest_obj = BuildManifest.model_validate_json(
        (cached_dist / "build_manifest.json").read_text(encoding="utf-8")
    )
    cards_raw = json.loads((cached_dist / "flashcards.json").read_text(encoding="utf-8"))

    assert audit_obj.passed is True
    assert audit_obj.health_score == 100
    assert len(graph_obj.nodes) == 3
    assert manifest_obj.ai_mode == "cached"
    assert manifest_obj.cache_hits == 3
    assert manifest_obj.cache_misses == 0
    assert isinstance(cards_raw, list) and len(cards_raw) > 0

    html = (cached_dist / "site" / "index.html").read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert '<link rel="stylesheet" href="styles.css">' in html
    assert '<script src="app.js"></script>' in html

    data_script_segment = html.split('<script id="vaultforge-data"', maxsplit=1)[1].split(
        '<script src="app.js">', maxsplit=1
    )[0]
    assert data_script_segment.count("</script>") == 1

    match = re.search(
        r'<script id="vaultforge-data" type="application/json">(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert match is not None
    embedded = json.loads(match.group(1).replace("<\\/", "</"))
    assert isinstance(embedded, dict)
    assert set(embedded.keys()) == {"graph", "audit", "flashcards", "manifest"}
