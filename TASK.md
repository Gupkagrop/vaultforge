# Project Living State Tracker (TASK.md)

> [!NOTE]
> **Назначение файла:** Живой журнал состояния проекта VaultForge для сквозной памяти между сессиями и фиксации этапов реализации и проверок CI/CD.

## 1. Project Health & Stage
- **Current Phase:** Phase 1: Scaffolding & Core Architecture
- **Status:** In Progress
- **Last Updated:** 2026-11-28 14:15
- **Active Branch:** `main`

## 2. Completed Milestones
- [x] **2026-11-28 Architecture Review:** Defined VaultForge scope and refined architecture with Momus (`the-ruthless-reviewer`).

## 3. Active Task (Current Focus)
- **Feature:** Core scaffolding, Python 3.12 environment, Russian Root CA cert bundling, and VaultForge core modules.
- **Target Files:**
  - `pyproject.toml`, `AGENTS.md`, `TASK.md`
  - `src/vaultforge/`
- **Verification Plan:** `uv sync --dev && uv run ruff check . && uv run mypy --strict src tests && uv run pytest -v`

## 4. Next Immediate Steps (Backlog)
- [ ] Implement `models.py`, `parser.py`, `audit.py`, `graph.py`
- [ ] Implement `gigachat.py` (`SingleFlightQueue`), `cache.py`, `site_builder.py`, `cli.py`
- [ ] Create curated `vault/` dataset and pre-populated `data/ai_cache.json`
- [ ] Implement full unit/concurrency/integration test suite
- [ ] Configure GitHub Actions `quality-ci.yml` and `project-ci.yml` + GitHub Pages
- [ ] Push to GitHub `Gupkagrop/vaultforge`, inspect live CI runs, and finalize docs (`README.md`, `SUBMISSION.md`, `AI_MODELS.md`)

## 5. Architectural Decisions & Blockers
- **Decisions Log:**
  - `2026-11-28`: Selected `VaultForge` with explicit `--ai-mode` (`deterministic | cached | live`), single git-committed `data/ai_cache.json`, pure-Python TF-IDF/PageRank/Fruchterman-Reingold layout, and 2-tier `SingleFlightQueue` (`GigaChat` + `GigaChat-Max`) to respect 1-stream GigaChat Freemium constraints and foreign CI runner reachability.
- **Known Blockers / Warnings:**
  - None currently.
