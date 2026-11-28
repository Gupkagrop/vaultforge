# VaultForge — компилятор базы знаний, аудитор и однопоточный конвейер GigaChat

[![Quality CI](https://github.com/Gupkagrop/vaultforge/actions/workflows/quality-ci.yml/badge.svg)](https://github.com/Gupkagrop/vaultforge/actions/workflows/quality-ci.yml)
[![Project CI](https://github.com/Gupkagrop/vaultforge/actions/workflows/project-ci.yml/badge.svg)](https://github.com/Gupkagrop/vaultforge/actions/workflows/project-ci.yml)

> [!NOTE]
> **Назначение файла:** Главная документация проекта VaultForge — описание цели, ценности для пользователя, архитектуры однопоточного конвейера GigaChat (`SingleFlightQueue` + SHA-256 кэш), команд CLI на базе `uv` и разделения Quality CI и Project CI.

**VaultForge** — инструмент для автоматической проверки, анализа и публикации Markdown/Obsidian-баз знаний (`vault/`) в виде структурированных JSON-отчётов и статического доступного веб-портала (`dist/site/`).

- **Репозиторий проекта:** <https://github.com/Gupkagrop/vaultforge>
- **Опубликованный портал (GitHub Pages):** <https://gupkagrop.github.io/vaultforge/>
- **Навигация для проверки:** [SUBMISSION.md](SUBMISSION.md)
- **Декларация ИИ-моделей:** [AI_MODELS.md](AI_MODELS.md)

---

## Зачем нужен проект и какую ценность он даёт

Базы знаний в стиле Obsidian со временем теряют целостность: появляются битые `[[wikilinks]]`, заметки-сироты без связей, ошибки YAML frontmatter и незакрытые блоки кода. Ручная проверка не масштабируется, а наивная интеграция облачных LLM ломает воспроизводимость сборок и упирается в лимиты API.

VaultForge решает обе задачи одним детерминированным конвейером:

1. **Строгий аудит (`audit`):** проверяет YAML frontmatter (`title`, `tags`, `aliases`, `created`, `status`), находит битые `[[wikilinks]]`, изолированные заметки-сироты, дубликаты заголовков и незакрытые code fences, рассчитывает `health_score` (0–100) и завершается с ненулевым кодом при нарушениях.
2. **Семантический граф знаний (`graph.py`):** строит TF-IDF векторы на чистом Python, вычисляет PageRank заметок, предлагает скрытые связи по косинусному сходству (по умолчанию с порогом `--similarity-threshold 0.05`) и рассчитывает раскладку графа Fruchterman-Reingold.
3. **ИИ-обогащение и карточки (`gigachat.py` + `cache.py`):** формирует краткие summary, предложенные теги, карточки активного повторения (`flashcards.json`) и сквозной синтез всей базы знаний.
4. **Доступный статический портал (`site_builder.py`):** генерирует `index.html`, `styles.css` и `app.js` без внешних CDN и `innerHTML` — с интерактивным SVG-графом, легендой связей, инспектором заметок и разделов, табличным каталогом с поиском и фильтром по тегам, тренажёром карточек с фильтром по заметке, отчётом аудита и переключением светлой/тёмной темы.

---

## Почему однопоточный GigaChat работает чисто

При работе с GigaChat API (особенно в контуре `GIGACHAT_API_PERS`) действует жёсткое ограничение на 1 одновременный поток генерации: параллельные запросы провоцируют `HTTP 429` и срывы сборки. Вместо попыток «пробить» лимит конкурентностью VaultForge проектировался вокруг четырёх инженерных инвариантов:

1. **Строгий однопоточный шлюз `SingleFlightQueue` (`src/vaultforge/gigachat.py`):**
   - Все запросы к `/chat/completions` проходят через `asyncio.Lock` в порядке FIFO (`peak_concurrency == 1`), что подтверждается автоматическим тестом конкурентности.
   - OAuth-токен кэшируется в памяти и обновляется за 60 секунд до истечения срока, а при `429 / 5xx` и сетевых сбоях выполняется экспоненциальный backoff.
2. **Двухуровневый роутинг без GigaChat Lite:**
   - Базовая модель `GigaChat` (Lite) полностью исключена из конфигурации по умолчанию из-за худшего следования строгой JSON-схеме.
   - Для обогащения заметок (`enrich_note`) по умолчанию используется **`GigaChat-Pro`**, а для общего синтеза базы знаний (`synthesize_vault`) — **`GigaChat-Max`** (модель можно переопределить через `GIGACHAT_SYNTHESIS_MODEL`, например на `GigaChat-Ultra`).
3. **Контентно-адресуемый SHA-256 кэш `data/ai_cache.json`:**
   - Каждая заметка имеет SHA-256 `content_hash`, а вся база — общий `vault_fingerprint` и версию промпта `PROMPT_VERSION = "v1"`.
   - Если содержимое заметок не менялось, обращений к внешнему API не происходит (`cache_hits`), а `verify-cache` гарантирует, что кэш в Git актуален. Для точечного обновления отдельной заметки в `live`-режиме служит флаг `--refresh-slug`.
   - Явный выбор режима `--ai-mode`: `cached` (строгая валидация кэша для CI и зарубежных раннеров), `deterministic` (офлайн-TF-IDF эвристики, 0 внешних вызовов) и `live` (однопоточные запросы к GigaChat API).
4. **Проверка сертификатов Минцифры РФ (`certs/russian_trusted_root_ca.pem`):**
   - Корневые и промежуточные сертификаты загружаются через `ssl.create_default_context().load_verify_locations(...)`.
   - Использование `verify=False` запрещено; при отсутствии PEM-файла в live-режиме клиент завершается явной ошибкой `GigaChatError`.

---

## Быстрый старт и команды CLI (`uv`)

Требования: **Python 3.12** и менеджер пакетов **`uv`**.

### 1. Установка зависимостей

```bash
uv sync --dev
```

### 2. Локальные переменные окружения (только для `--ai-mode live`)

Для режимов `cached` и `deterministic` ключи API не нужны. Для live-обогащения скопируйте шаблон `.env.example` в `.env` (файл `.env` добавлен в `.gitignore` и никогда не коммитится):

```bash
cp .env.example .env
# Задайте локально GIGACHAT_CREDENTIALS=<Base64(ClientID:ClientSecret)>
```

Основные переменные из `.env.example`:
- `GIGACHAT_CREDENTIALS` — OAuth-ключ авторизации (в CI передаётся только через GitHub Secrets);
- `GIGACHAT_SCOPE` — по умолчанию `GIGACHAT_API_PERS`;
- `GIGACHAT_CA_BUNDLE` — путь к `certs/russian_trusted_root_ca.pem`;
- `GIGACHAT_NOTE_MODEL` — по умолчанию `GigaChat-Pro`;
- `GIGACHAT_SYNTHESIS_MODEL` — по умолчанию `GigaChat-Max`.

### 3. Основные команды `vaultforge`

```bash
# Аудит заметок и ссылок (падает при ошибках и предупреждениях)
uv run vaultforge audit --vault vault --fail-on-warnings

# Проверка актуальности SHA-256 хэшей в data/ai_cache.json
uv run vaultforge verify-cache --vault vault --cache data/ai_cache.json

# Предгенерация или обновление кэша (deterministic или live)
uv run vaultforge enrich --vault vault --cache data/ai_cache.json --ai-mode deterministic

# Выборочное переобогащение одной/нескольких заметок в live-режиме даже при совпадении content_hash
uv run vaultforge enrich --vault vault --cache data/ai_cache.json --ai-mode live --refresh-slug 00-index-vaultforge

# Полная сборка отчётов, JSON-артефактов и статического портала в dist/
# (--similarity-threshold по умолчанию 0.05 управляет порогом TF-IDF рекомендаций)
uv run vaultforge build --vault vault --ai-mode cached --strict-audit --similarity-threshold 0.05 --out dist
```

Ключевые опции подкоманд:
- `enrich --refresh-slug <slug>` (можно передавать несколько раз): в `--ai-mode live` помечает указанный `slug` как требующий перегенерации, даже если `content_hash` и `provider == "gigachat"` в `data/ai_cache.json` совпадают.
- `build --similarity-threshold <float>` (по умолчанию `0.05`): минимальное косинусное сходство TF-IDF между несвязанными заметками для добавления `suggested`-ребра в граф знаний.

### 4. Локальные проверки качества (Quality Gate)

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src tests
uv run pytest -v
```

---

## Разделение Quality CI и Project CI

В проекте настроены два раздельных workflow в каталоге `.github/workflows/`:

| Workflow | Файл | Триггеры | Назначение и ключевые проверки |
| --- | --- | --- | --- |
| **Quality CI** | [.github/workflows/quality-ci.yml](.github/workflows/quality-ci.yml) | `push` (`main`, `**`), `pull_request` (`main`) | Контроль качества кода и инвариантов без компромиссов: 1) `static-quality` (`ruff check`, `ruff format --check`, `mypy --strict src tests` + таблица исходов в `$GITHUB_STEP_SUMMARY`); 2) `unit-and-concurrency-tests` (`pytest -v --tb=short --junitxml=/tmp/pytest-results.xml`, проверка `SingleFlightQueue` на `peak_concurrency == 1` + Python-отчёт `total/passed/failed/skipped` в `$GITHUB_STEP_SUMMARY`); 3) `vault-integrity-and-smoke` (`audit --fail-on-warnings`, `verify-cache`, `build --ai-mode cached --strict-audit` в `/tmp/smoke-dist`, проверка JSON/HTML-артефактов, `node --check /tmp/smoke-dist/site/app.js` + запрет `innerHTML`, негативный smoke-check аудита на сломанной ссылке `[[missing-target]]` с ожиданием `exit != 0` и итоговая сводка в `$GITHUB_STEP_SUMMARY`). |
| **Project CI** | [.github/workflows/project-ci.yml](.github/workflows/project-ci.yml) | `push` (`main`), `workflow_dispatch` (`ai_mode`: `cached \| deterministic \| live`) | Продуктовая сборка и публикация: 1) `build-portal` собирает `dist/`, записывает сводку и `dist/REPORT.md` в `$GITHUB_STEP_SUMMARY`, публикует артефакт `vaultforge-portal-bundle` (`actions/upload-artifact@v4`) и подготавливает `dist/site`; 2) `deploy-pages` публикует статический портал на GitHub Pages (`actions/deploy-pages@v4`). |

---

## Структура репозитория

- `src/vaultforge/` — исходный код (`models.py`, `parser.py`, `audit.py`, `graph.py`, `cache.py`, `gigachat.py`, `site_builder.py`, `cli.py`).
- `vault/` — курируемая база знаний в формате Obsidian/Markdown со сквозными `[[wikilinks]]`.
- `data/ai_cache.json` — детерминированный SHA-256 кэш обогащений и синтеза базы знаний.
- `certs/russian_trusted_root_ca.pem` — цепочка сертификатов Минцифры РФ для live-доступа к GigaChat.
- `tests/` — модульные, интеграционные и асинхронные тесты однопоточной очереди.
- `.github/workflows/` — конфигурации `Quality CI` и `Project CI`.
