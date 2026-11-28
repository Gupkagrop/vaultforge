# Project Operational Guidelines (AGENTS.md)

> [!NOTE]
> **Назначение файла:** Компактный проектный контракт для AI-агентов (инструменты, команды сборки/проверки, архитектурные инварианты и запретные зоны проекта VaultForge).

## 1. Project & Stack
- **Project:** VaultForge — Markdown/Obsidian Knowledge Base Compiler, Auditor & Single-Stream GigaChat Pipeline
- **Platform & Stack:** Python 3.12 (`uv`), Pydantic v2, PyYAML, HTTPX, Vanilla HTML/CSS/SVG Portal
- **Package Manager:** `uv`

## 2. Exact Commands (Harness Sensors)
- **Install:** `uv sync --dev`
- **Lint & Format:** `uv run ruff check . && uv run ruff format --check .`
- **Typecheck:** `uv run mypy --strict src tests`
- **Targeted Test:** `uv run pytest tests/test_gigachat_single_flight.py -v`
- **Full Test Suite:** `uv run pytest -v`
- **Vault Audit & Build:** `uv run vaultforge build --vault vault --ai-mode cached --strict-audit --out dist`

## 3. Session Orientation
1. Run `git status` and `git log -n 5 --oneline`.
2. Read `TASK.md` in the repository root.
3. Inspect targeted modules under `src/vaultforge/` and `tests/` before editing.

## 4. Gotchas & Do-Not-Touch Boundaries
- **Single-Stream Invariant:** All live GigaChat calls MUST flow through `SingleFlightQueue` (`asyncio.Lock` FIFO, `max_concurrency == 1`). Never parallelize GigaChat requests with `asyncio.gather` bypassing the lock.
- **TLS / Russian CA:** Never disable SSL verification (`verify=False`) for GigaChat. Always load `certs/russian_trusted_root_ca.pem` via `ssl.create_default_context`.
- **No Silent CI Fallbacks:** In CI, `--ai-mode cached` validates `data/ai_cache.json` hashes explicitly; `--ai-mode live` fails loudly on network/auth errors instead of silently turning red checks green.
- **Do-Not-Touch:** Never commit `.env`, API tokens, or real secrets.

## 5. Coding & Pre-Commit Gate
- Early returns (nesting <= 3), single-purpose functions (<= 30-40 lines), strict typing (`mypy --strict`, zero `Any` leaks).
- English identifiers and filenames; Russian inline comments, docstrings, and Git commit messages (`feat: ...`).
- Before finishing: `ruff check`, `ruff format --check`, `mypy --strict`, `pytest -v`, and `vaultforge build --ai-mode cached --strict-audit` must all pass green, and `TASK.md` must be updated.
