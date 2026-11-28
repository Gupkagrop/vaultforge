# Навигационная карта проверки проекта VaultForge (SUBMISSION.md)

> [!NOTE]
> **Назначение файла:** Единая точка входа и карта навигации для преподавателя/проверяющего — прямые ссылки на репозиторий, Quality CI, Project CI, проверяемый артефакт сборки, GitHub Pages и инструкции локальной проверки.

---

## 1. Ключевые ссылки проекта

| Ресурс | Ссылка / идентификатор | Назначение |
| --- | --- | --- |
| **Исходный репозиторий (GitHub)** | <https://github.com/Gupkagrop/vaultforge> | Публичный репозиторий с кодом, тестами, базой знаний `vault/` и кэшем |
| **Опубликованный портал (GitHub Pages)** | <https://gupkagrop.github.io/vaultforge/> | Рабочий интерактивный веб-портал: граф, инспектор, таблица заметок, карточки, аудит |
| **Workflow Quality CI** | [.github/workflows/quality-ci.yml](.github/workflows/quality-ci.yml) · [GitHub Actions](https://github.com/Gupkagrop/vaultforge/actions/workflows/quality-ci.yml) | Линтинг, форматирование, строгая типизация, тесты конкурентности и smoke-сборка |
| **Workflow Project CI** | [.github/workflows/project-ci.yml](.github/workflows/project-ci.yml) · [GitHub Actions](https://github.com/Gupkagrop/vaultforge/actions/workflows/project-ci.yml) | Сборка портала, Step Summary, артефакт `vaultforge-portal-bundle` и деплой на GitHub Pages |
| **Проверяемый артефакт сборки** | `vaultforge-portal-bundle` | ZIP-артефакт в запуске `Project CI` с `audit.json`, `graph.json`, `flashcards.json`, `build_manifest.json`, `REPORT.md` и `site/` |
| **Основная документация** | [README.md](README.md) | Архитектура, CLI-команды `uv`, устройство однопоточной очереди и кэша |
| **Декларация ИИ-моделей** | [AI_MODELS.md](AI_MODELS.md) | Runtime-модели (`GigaChat-Pro`, `GigaChat-Max` / `GigaChat-Ultra`) и модели разработки |

---

## 2. Что проверяют пайплайны CI/CD

### Quality CI ([`.github/workflows/quality-ci.yml`](.github/workflows/quality-ci.yml))
1. **`static-quality`:** `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy --strict src tests`.
2. **`unit-and-concurrency-tests`:** `uv run pytest -v --tb=short` — включает тест `SingleFlightQueue` с конкурентным `asyncio.gather` и проверкой `peak_concurrency == 1`, тесты OAuth/ретраев, парсера, аудитора, графа, кэша и CLI.
3. **`vault-integrity-and-smoke`:** запускается после прохождения первых двух job (`needs: [static-quality, unit-and-concurrency-tests]`), выполняет:
   - `uv run vaultforge audit --vault vault --fail-on-warnings`
   - `uv run vaultforge verify-cache --vault vault --cache data/ai_cache.json`
   - `uv run vaultforge build --vault vault --ai-mode cached --strict-audit --out /tmp/smoke-dist`
   - Python-проверку непустого наличия `audit.json`, `graph.json`, `flashcards.json`, `REPORT.md`, `site/index.html` и условия `audit.passed is True`.

### Project CI ([`.github/workflows/project-ci.yml`](.github/workflows/project-ci.yml))
1. **`build-portal`:** запускается на `push` в `main` или вручную (`workflow_dispatch` с параметром `ai_mode`: `cached | deterministic | live`), строит `dist/` со `--strict-audit`, добавляет отчёт `dist/REPORT.md` в `$GITHUB_STEP_SUMMARY`, загружает бандл `vaultforge-portal-bundle` (`dist/`) и артефакт для GitHub Pages (`dist/site`).
2. **`deploy-pages`:** разворачивает `dist/site` в окружение `github-pages` через `actions/deploy-pages@v4`.

---

## 3. Живые ссылки на запуски CI

- **Quality CI (все запуски и последний прогон на `main`):** <https://github.com/Gupkagrop/vaultforge/actions/workflows/quality-ci.yml> (включая подтверждённый зелёный прогон на коммите `7b6931c`: <https://github.com/Gupkagrop/vaultforge/actions/runs/46131599719> — все 3 job `success`).
- **Project CI (все запуски, артефакт `vaultforge-portal-bundle` и публикация Pages):** <https://github.com/Gupkagrop/vaultforge/actions/workflows/project-ci.yml> (артефакт `vaultforge-portal-bundle` прикрепляется к каждому успешному запуску в разделе `Artifacts` и `Summary`).
- **Опубликованный портал GitHub Pages:** <https://gupkagrop.github.io/vaultforge/>.
- **Как проверить результат Project CI:** открыть последний зелёный запуск `Project CI` → посмотреть таблицу/отчёт `REPORT.md` прямо в `Summary` → скачать `vaultforge-portal-bundle` (ZIP с `audit.json`, `graph.json`, `flashcards.json`, `build_manifest.json`, `REPORT.md`, `site/`) → или открыть живой сайт по ссылке GitHub Pages.

---

## 4. Локальная проверка за 4 команды

```bash
uv sync --dev
uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src tests
uv run pytest -v
uv run vaultforge build --vault vault --ai-mode cached --strict-audit --out dist
```
