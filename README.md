# Creator Assistant

[![CI](https://github.com/guozhenling/creator-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/guozhenling/creator-assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)

**A creator-analytics pipeline that turns competitor content into a 30-day content plan.**

Creator Assistant ingests creator profiles and posts from **YouTube, Douyin and Xiaohongshu**, normalises them into one schema, detects signals such as breakout content and creator momentum, analyses what makes titles, hooks and covers work, and then produces a deterministic **30-day content calendar** for a new account. An LLM can optionally polish the wording.

It runs as a local FastAPI workbench with background tasks, a SQLite or PostgreSQL store and Markdown reports.

---

## Features

| Area | What it does |
|---|---|
| **Ingestion** | Parses platform payloads into a canonical `RawRecord`. Live collection: YouTube via `yt-dlp`, Xiaohongshu via profile HTML plus an optional Playwright fallback. Bulk import from JSON for Douyin. |
| **Normalisation & storage** | One schema for creators, content items and metric snapshots. Writes are idempotent upserts keyed on `(platform, id)`. |
| **Signals** | Deterministic detectors for breakout content, creator growth acceleration, topic trends and benchmark gaps. |
| **Paradigm analysis** | Rule-based title-hook classification, image features from covers (PIL), and optional LLM clustering of top titles into reusable patterns. |
| **Content decision** | Benchmark evidence → scored topic opportunities (six sub-scores plus a risk penalty) → content pillars → 30-day calendar → per-topic execution briefs. |
| **Workbench** | Server-rendered UI with a background task runner, a task drawer, a live event log and a report centre. It shares the *Workbench UI* design system with [TaleToon](https://github.com/guozhenling/taletoon). |
| **English / 中文** | English by default, 中文 one click away. Pages are written in Chinese, and an exact-match dictionary translates them in the browser. `tests/test_ui_i18n.py` renders every page and fails if a static string has no English translation. |

## Architecture

```mermaid
flowchart LR
    subgraph Ingest
        A[YouTube / yt-dlp] --> C
        B[Xiaohongshu HTML] --> C
        J[JSON import] --> C
        C[Platform collectors<br/>parse_creator_payload]
    end
    C -->|RawRecord| N[normalization.py]
    N --> O[Orchestrator<br/>run_fixture_preview]
    O --> S[Signal agents]
    O --> DB[(SQLAlchemy<br/>SQLite / Postgres)]
    S --> R[Markdown reports]
    DB --> P[Paradigm analysis]
    DB --> D[Content decision<br/>evidence → scoring → planner]
    D -. optional .-> L[LLM enhancer<br/>falls back on error]
    D --> R
    W[FastAPI workbench<br/>+ task runner] --> O
    W --> D
```

Every entry point (API, CLI, background task) produces a platform-shaped payload and hands it to the same `Orchestrator.run_fixture_preview` pipeline. Adding a new source therefore only means writing a collector.

### Design decisions

- **Parser-first, no silent fallbacks.** When live collection fails, it raises `LiveCollectError`, which surfaces as HTTP 502 or a failed task. It never quietly substitutes fixture data, so a report always reflects real input or fails loudly.
- **Deterministic core, LLM at the edges.** Scoring and planning are pure functions. The LLM layer only rewrites copy, takes an injectable `chat_fn`, and falls back to the template output if it gets malformed responses.
- **Secrets never reach the UI or logs.** Task events go through a sanitiser that redacts keys, cookies and tokens before they are persisted.
- **Schema under test.** A test runs `alembic upgrade` → `alembic check` → `downgrade`, so migrations cannot drift from the ORM models.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'

./run-web.sh                     # http://127.0.0.1:8001  (API docs at /docs; PORT=… to change)
./run-web.sh --reset-db          # start over: old DB + work/raw moved to work/backups/<time>/
```

Without any API keys, the app runs in fixture mode using the sample payloads in `tests/fixtures/`.

Other entry points:

```bash
ca-daily-job --platform douyin --benchmark-group-id 1      # benchmark run + report
ca-import-json payloads.json                                # import external JSON
ca-run-paradigms --platform youtube --creator-id <id> --nickname <name>
alembic upgrade head                                        # managed databases
```

Configuration lives in `.env`; see [`.env.example`](.env.example). YouTube live collection needs [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) on your `PATH`. Live Xiaohongshu collection needs `XIAOHONGSHU_COOKIE`, and the browser fallback needs `pip install -e '.[browser]'`.

## Development

```bash
pytest -n auto          # ~390 tests, no network access (enforced by a conftest guard)
ruff check . && ruff format --check .
```

CI runs lint plus the test suite on Python 3.11, 3.12 and 3.13.

```
src/creator_assistant/
  platforms/        collectors (YouTube, Douyin, Xiaohongshu) + live collection
  normalization.py  payload → canonical records
  agents/           signal detectors, paradigm analysis, orchestrator, reporting
  content_decision/ evidence loading, opportunity scoring, planner, LLM enhancer
  cover_semantics/  multimodal cover analysis and aggregation
  db/               SQLAlchemy models, repositories, sessions
  workbench/        background task runner + serializers
  api/              FastAPI routes and server-rendered pages
migrations/         Alembic
```

## Notes and limitations

- The workbench UI is in Simplified Chinese, because the original users are Chinese-language creators. The API and code are in English.
- Douyin live collection is disabled because of platform anti-bot measures. Use JSON import instead.
- Background tasks run in in-process threads, which suits a single-user local tool. A multi-user deployment would move them to a durable queue such as RQ or Celery.

## Related

[TaleToon](https://github.com/guozhenling/taletoon) is a sibling project. It is an LLM-orchestrated pipeline that turns public-domain fairy tales into narrated comic videos.
