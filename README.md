# SIGNAL - Topic Intelligence Platform

SIGNAL collects RSS coverage, classifies stories into topics, calculates topic hotness from measurable coverage signals, and generates daily and topic-specific briefings. It uses FastAPI, SQLite, React, APScheduler, and the existing DeepSeek or Ollama-compatible LLM integration.

## Features

- RSS collection with URL-based deduplication
- Automatic LLM classification of new stories into multiple topics and named entities
- Topic normalization and many-to-many article/topic relationships
- Hot Topics dashboard with score, trend, time filters, and search
- Topic detail pages with news sorting and date filters
- Source-linked topic briefings with saved history
- Daily briefing generation and manual troubleshooting controls
- Optional Docker Compose deployment

The app does **not** scrape full publisher websites. RSS descriptions are the initial article content and some feeds provide short excerpts. Respect publisher terms and copyright.

## Architecture and database

```text
RSS feeds -> FastAPI collector -> SQLite articles -> LLM classification
                                            |              |
                                            v              v
                                     topics/entities -> hotness metrics
                                                            |
                                                            v
                                            React Hot Topics + briefings
```

Existing `articles`, `analyses`, and `briefings` tables are retained. Startup migrations add article analysis state and importance fields, then create `topics`, `article_topics`, `article_entities`, `topic_metrics`, and `topic_briefings`. Existing rows are preserved and linked to low-confidence topics derived from their previous categories and tags.

## Run with Docker Compose

1. Copy `.env.example` to `.env` and configure the LLM key/provider.
2. Run `docker compose up --build`.
3. Open the frontend at http://localhost:5173 and API docs at http://localhost:8000/docs.

The backend persists SQLite in the `signal_data` volume. Scheduler jobs run in the backend container when enabled.

## Run locally

Backend (Python 3.12+):

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install .
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend (Node.js 20+):

```bash
cd frontend
npm install
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:8000`.

## First use

The Hot Topics dashboard is the homepage. Use **Collect RSS** to fetch stories; new records are classified automatically. Scheduled collection does the same every 30 minutes when enabled. Add or remove followed topics from the **Interests** page; there are no baked-in user interests. Open a topic to inspect its stories and click **Brief This Topic** to generate and save a sourced report. **Analyze pending** remains available for retry and troubleshooting; its response reports successful, failed, and skipped articles. The Briefings view keeps daily reports available.

## LLM configuration

DeepSeek is the default:

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

For an OpenAI-compatible endpoint or local Ollama:

```env
LLM_PROVIDER=openai_compatible
LLM_API_KEY=ollama
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_MODEL=qwen2.5:7b
```

The model must support JSON object responses. Do not commit `.env` or expose API keys in frontend configuration.

## Scheduler and hotness

Scheduling is enabled by default. Configure:

```env
ENABLE_SCHEDULER=true
COLLECT_INTERVAL_MINUTES=30
DAILY_BRIEFING_HOUR=8
DAILY_BRIEFING_MINUTE=0
APP_TIMEZONE=Asia/Singapore
```

Collection and classification run every 30 minutes; the daily briefing runs at 8:00 AM Singapore time. Jobs use one maximum instance and coalescing. For multiple backend replicas, disable the in-process scheduler and run one dedicated worker.

Hotness is calculated for each selected period with these initial weights: 35% article volume and growth, 30% distinct source coverage, 20% recency, and 15% average AI importance. Labels are configurable with `HOT_TOPIC_VERY_HOT` (80), `HOT_TOPIC_TRENDING` (60), and `HOT_TOPIC_ACTIVE` (40).

## Topic API

- `GET /api/topics?period=today|24h|7d|all&search=...`
- `GET /api/topics/{slug}?period=...&sort=latest|important|relevant`
- `POST /api/topics/{slug}/brief?period=...`
- `GET /api/important?period=...&limit=6`

Other existing collection, article, preferences, and daily briefing endpoints remain available.

## Limitations

- AI-generated summaries and scores can be inaccurate; verify important claims with the linked source.
- RSS feeds may omit article bodies or provide truncated descriptions.
- Hotness is a coverage signal, not a measure of truth.
- The in-process scheduler is intended for a single backend instance.
