# Project Living State Tracker (TASK.md)

> [!NOTE]
> **Назначение файла:** Живой журнал состояния проекта VaultForge для сквозной памяти между сессиями и фиксации этапов реализации и проверок CI/CD.

## 1. Project Health & Stage
- **Current Phase:** Phase 4: Final Polish & Rubric Optimization
- **Status:** In Progress (Phase 4 Polish Applied — Final Gate & Push Pending)
- **Last Updated:** 2026-11-28 15:15
- **Active Branch:** `main`

## 2. Completed Milestones
- [x] **2026-11-28 Architecture Review:** Defined VaultForge scope and refined architecture with Momus (`the-ruthless-reviewer`).
- [x] **Core Modules & Security (`src/vaultforge/`):** Implemented `models.py`, `parser.py`, `audit.py`, `graph.py`, `cache.py`, `gigachat.py` (`SingleFlightQueue`, `GigaChat-Pro` + `GigaChat-Max`, hard-fail on missing Russian CA bundle), `site_builder.py`, `cli.py`, `.gitattributes` (LF), `py.typed`.
- [x] **Curated Vault & Deterministic Cache (`7b6931c`):** Populated 8 interconnected Markdown notes in `vault/` (32 wikilinks, health 100/100) and SHA-256 `data/ai_cache.json`.
- [x] **Test Suite & Static Checks:** Implemented 6 pytest modules (`tests/*.py`) and verified `ruff check`, `ruff format --check`, `mypy --strict src tests`, `vaultforge audit --fail-on-warnings`, and `vaultforge verify-cache`.
- [x] **CI/CD Workflows & GitHub Pages (`7b6931c`, `ab6acdd`):** Enabled GitHub Pages (`Source: GitHub Actions`), published `Quality CI` + `Project CI`, and verified green runs on `main`.
- [x] **Live GigaChat-Pro/Max Enrichment (`a70fe42`, `e2155cd`):** Upgraded `deterministic`-cache entries to live `GigaChat-Pro` + `GigaChat-Max` answers with unescaped-quote JSON repair; verified green `Quality CI` (`46132939303`) and `Project CI` (`46132939316`).
- [x] **Phase 4 CI & Documentation Polish:** Enhanced `.github/workflows/quality-ci.yml` (`$GITHUB_STEP_SUMMARY` diagnostics in all 3 jobs, JUnit XML test summary, `node --check` + no-`innerHTML` assertion, negative audit smoke-check on broken `[[missing-target]]`), updated `README.md` (CI badges, `--refresh-slug`, `--similarity-threshold 0.05`, updated Quality CI table), and updated `SUBMISSION.md` (`e2155cd` run links + CI/CD evolution table).

## 3. Active Task (Current Focus)
- **Feature:** Phase 4: Final Polish & Rubric Optimization (core prompt/threshold calibration, portal UX polish, hardened `Quality CI`, and documentation updates).
- **Target Files:**
  - `.github/workflows/quality-ci.yml`, `README.md`, `SUBMISSION.md`, `TASK.md`
  - Parallel tracks in swarm: `src/vaultforge/gigachat.py`, `src/vaultforge/graph.py`, `src/vaultforge/cli.py`, `src/vaultforge/site_builder.py`, `tests/test_graph.py`, `tests/test_cli_and_build.py`
- **Verification Plan:** Run full static (`ruff`, `mypy --strict`), unit (`pytest`), YAML, JS (`node --check`), negative audit, and cached smoke build checks before final commit/push to `main`.

## 4. Next Immediate Steps (Backlog)
- [ ] Run full repository verification gate (`ruff check`, `ruff format --check`, `mypy --strict src tests`, `pytest -v`, `vaultforge build --vault vault --ai-mode cached --strict-audit`) after all parallel polish tracks complete.
- [ ] Commit and push final Phase 4 polish to `main`, then confirm green `Quality CI` and `Project CI` runs (including `vaultforge-portal-bundle` and live GitHub Pages at `https://gupkagrop.github.io/vaultforge/`).

## 5. Architectural Decisions & Blockers
- **Decisions Log:**
  - `2026-11-28`: Selected `VaultForge` with explicit `--ai-mode` (`deterministic | cached | live`), single git-committed `data/ai_cache.json`, pure-Python TF-IDF/PageRank/Fruchterman-Reingold layout, and 2-tier `SingleFlightQueue` (`GigaChat-Pro` + `GigaChat-Max`, excluding GigaChat Lite).
  - `2026-11-28`: Enabled GitHub Pages (`Source: GitHub Actions`) for `Gupkagrop/vaultforge` and verified `e2155cd` runs (`Quality CI` `46132939303`, `Project CI` `46132939316`).
  - `2026-11-28`: Calibrated default TF-IDF `--similarity-threshold` to `0.05`, added `--refresh-slug` for selective live cache regeneration, guarded `enrich_note` prompt against meta-questions about JSON/quotes, and added `node --check`, negative audit smoke-check, and `$GITHUB_STEP_SUMMARY` reporting to `Quality CI`.
- **Known Blockers / Warnings:**
  - None currently.
