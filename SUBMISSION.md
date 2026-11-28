# Навигационная карта проверки проекта VaultForge (SUBMISSION.md)

> [!NOTE]
> **Назначение файла:** Единая точка входа и карта навигации для преподавателя/проверяющего — прямые ссылки на репозиторий, Quality CI, Project CI, проверяемый артефакт сборки, GitHub Pages, историю реакции на ошибки в CI/CD и инструкции локальной проверки.

---

## 1. Ключевые ссылки проекта

| Ресурс | Ссылка / идентификатор | Назначение |
| --- | --- | --- |
| **Исходный репозиторий (GitHub)** | <https://github.com/Gupkagrop/vaultforge> | Публичный репозиторий с кодом, тестами, базой знаний `vault/` и кэшем |
| **Опубликованный портал (GitHub Pages)** | <https://gupkagrop.github.io/vaultforge/> | Рабочий интерактивный веб-портал: граф с легендой, инспектор, таблица заметок, карточки, аудит |
| **Workflow Quality CI** | [.github/workflows/quality-ci.yml](.github/workflows/quality-ci.yml) · [GitHub Actions](https://github.com/Gupkagrop/vaultforge/actions/workflows/quality-ci.yml) | Линтинг, форматирование, строгая типизация, тесты конкурентности, `node --check` и negative/positive smoke-проверки |
| **Workflow Project CI** | [.github/workflows/project-ci.yml](.github/workflows/project-ci.yml) · [GitHub Actions](https://github.com/Gupkagrop/vaultforge/actions/workflows/project-ci.yml) | Сборка портала, Step Summary, артефакт `vaultforge-portal-bundle` и деплой на GitHub Pages |
| **Проверяемый артефакт сборки** | `vaultforge-portal-bundle` | ZIP-артефакт в запуске `Project CI` с `audit.json`, `graph.json`, `flashcards.json`, `build_manifest.json`, `REPORT.md` и `site/` |
| **Основная документация** | [README.md](README.md) | Архитектура, CLI-команды `uv`, устройство однопоточной очереди и кэша |
| **Декларация ИИ-моделей** | [AI_MODELS.md](AI_MODELS.md) | Runtime-модели (`GigaChat-Pro`, `GigaChat-Max` / `GigaChat-Ultra`) и модели разработки |

---

## 2. Что проверяют пайплайны CI/CD

### Quality CI ([`.github/workflows/quality-ci.yml`](.github/workflows/quality-ci.yml))
1. **`static-quality`:** `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy --strict src tests` + диагностическая таблица исходов (`${{ steps.*.outcome }}`) в `$GITHUB_STEP_SUMMARY` (`if: always()`).
2. **`unit-and-concurrency-tests`:** `uv run pytest -v --tb=short --junitxml=/tmp/pytest-results.xml` (включая тест `SingleFlightQueue` с `asyncio.gather` и проверкой `peak_concurrency == 1`, OAuth/ретраи, парсер, аудитор, граф, кэш и CLI) + Python-разбор `/tmp/pytest-results.xml` со счётчиками `total / passed / failed / skipped` в `$GITHUB_STEP_SUMMARY`.
3. **`vault-integrity-and-smoke`:** запускается после прохождения первых двух job (`needs: [static-quality, unit-and-concurrency-tests]`), выполняет:
   - `uv run vaultforge audit --vault vault --fail-on-warnings`
   - `uv run vaultforge verify-cache --vault vault --cache data/ai_cache.json`
   - `uv run vaultforge build --vault vault --ai-mode cached --strict-audit --out /tmp/smoke-dist`
   - Python-проверку непустого наличия `audit.json`, `graph.json`, `flashcards.json`, `build_manifest.json`, `REPORT.md`, `site/index.html`, `site/styles.css`, `site/app.js` и условия `audit.passed is True`
   - `node --check /tmp/smoke-dist/site/app.js` и утверждение `'innerHTML' not in app_js`
   - **Negative audit smoke-check:** создаёт `/tmp/bad-vault/broken.md` с валидным frontmatter и битой ссылкой `[[missing-target]]` и проверяет, что `vaultforge audit --vault /tmp/bad-vault` завершается с ненулевым кодом выхода (`test "$ec" -ne 0`)
   - публикацию сводки всех шагов в `$GITHUB_STEP_SUMMARY` (`if: always()`).

### Project CI ([`.github/workflows/project-ci.yml`](.github/workflows/project-ci.yml))
1. **`build-portal`:** запускается на `push` в `main` или вручную (`workflow_dispatch` с параметром `ai_mode`: `cached | deterministic | live`), строит `dist/` со `--strict-audit`, добавляет отчёт `dist/REPORT.md` в `$GITHUB_STEP_SUMMARY`, загружает бандл `vaultforge-portal-bundle` (`dist/`) и артефакт для GitHub Pages (`dist/site`).
2. **`deploy-pages`:** разворачивает `dist/site` в окружение `github-pages` через `actions/deploy-pages@v4`.

---

## 3. Живые ссылки на запуски CI

- **Quality CI — подтверждённый зелёный прогон на коммите `e2155cd`:** <https://github.com/Gupkagrop/vaultforge/actions/runs/46132939303> (все 3 job `success`).
- **Quality CI (лента всех запусков, включая актуальный прогон финального коммита):** <https://github.com/Gupkagrop/vaultforge/actions/workflows/quality-ci.yml>.
- **Project CI — подтверждённый зелёный прогон на коммите `e2155cd`:** <https://github.com/Gupkagrop/vaultforge/actions/runs/46132939316> (сборка портала, `REPORT.md` в `Summary`, артефакт `vaultforge-portal-bundle` и деплой на GitHub Pages).
- **Project CI (лента всех запусков, включая актуальный прогон финального коммита):** <https://github.com/Gupkagrop/vaultforge/actions/workflows/project-ci.yml>.
- **Опубликованный портал GitHub Pages:** <https://gupkagrop.github.io/vaultforge/>.
- **Как проверить результат Project CI:** открыть последний зелёный запуск `Project CI` → посмотреть таблицу/отчёт `REPORT.md` прямо в `Summary` → скачать `vaultforge-portal-bundle` (ZIP с `audit.json`, `graph.json`, `flashcards.json`, `build_manifest.json`, `REPORT.md`, `site/`) → или открыть живой сайт по ссылке GitHub Pages.

---

## 4. Реакция на замечания и эволюция качества в CI/CD

| Этап / коммит / запуск | Выявленная проблема или замечание | Принятое инженерное решение |
| --- | --- | --- |
| **Pre-push gate (`7b6931c`)** | Ложные ошибки `RUF001–RUF003` на кириллицу в русских строках/докстрингах, 18 ошибок `import-untyped` в `mypy --strict tests` и ошибка типа `severity: str` в `audit.py` | В `pyproject.toml` добавлено `ignore = ["RUF001", "RUF002", "RUF003"]`, создан PEP 561 маркер `src/vaultforge/py.typed`, переменная `severity` в `audit.py` типизирована как `AuditSeverity` |
| **Project CI `46131599765`** | Первый прогон `Project CI` завершился ошибкой на шаге `Configure GitHub Pages` (`actions/configure-pages@v5`), так как GitHub Pages ещё не был включён в настройках репозитория | Включён GitHub Pages (`Source: GitHub Actions`); последующие прогоны (`46132292034`, `46132939316`) полностью зелёные с живым деплоем |
| **Fix `a70fe42`** | При запуске `--ai-mode live` заметки с уже существующим `deterministic`-кэшем считались валидными по `content_hash` и не обновлялись ответами `GigaChat-Pro` | В `gigachat.py` добавлено требование `entry.provider == "gigachat"` для cache-hit в `live`-режиме — офлайн-кэш автоматически обновляется живыми ответами модели |
| **Live-обогащение `e2155cd`** | В отдельных ответах `GigaChat-Pro` встречались неэкранированные двойные кавычки внутри JSON-строк, вызывавшие ошибку парсинга | Добавлено детерминированное авто-восстановление JSON и правило использовать «ёлочки» в промпте; кэш всех 8 заметок и синтеза `GigaChat-Max` успешно заполнен |
| **Финальный полиш (рубрика и UX)** | Мета-вопросы про JSON/кавычки в карточках, слишком высокий порог TF-IDF скрывал реальные связи (`0.050–0.072`), отсутствовала синтаксическая проверка JS и негативный тест аудита в CI | Усилен `system_prompt` в `enrich_note` + добавлен `--refresh-slug`; порог `--similarity-threshold` откалиброван до `0.05`; в `Quality CI` добавлены `node --check` + запрет `innerHTML`, negative audit smoke-check и `$GITHUB_STEP_SUMMARY` во всех 3 job |

---

## 5. Локальная проверка за 4 команды

```bash
uv sync --dev
uv run ruff check . && uv run ruff format --check . && uv run mypy --strict src tests
uv run pytest -v
uv run vaultforge build --vault vault --ai-mode cached --strict-audit --out dist
```
