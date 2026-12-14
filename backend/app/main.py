import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .ai_service import AnalysisBatchError, analyze_pending
from .briefing_service import (
    generate_briefing,
    generate_topic_briefing,
    get_briefing,
    list_briefings,
)
from .config import settings
from .db import init_db
from .llm import LLMNotConfiguredError
from .news import collect_news, list_articles, list_sources, seed_sources
from .preferences_service import get_interests, update_interests
from .scheduler import start_scheduler, stop_scheduler
from .schemas import PreferencesUpdate
from .topic_service import get_topic_detail, list_important_articles, list_topics

logger = logging.getLogger(__name__)

TopicPeriod = Literal["today", "24h", "7d", "all"]
ArticleSort = Literal["latest", "important", "relevant"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_sources()
    if settings.enable_scheduler:
        start_scheduler()
    try:
        yield
    finally:
        if settings.enable_scheduler:
            stop_scheduler()


app = FastAPI(
    title="SIGNAL Topic Intelligence API",
    version="1.0.0",
    description="RSS collection, automatic topic intelligence, hotness metrics, and AI briefings.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "signal-news-briefing"}


@app.get("/api/sources")
def sources():
    return list_sources()


@app.post("/api/collect")
def collect():
    return collect_news()


@app.get("/api/articles")
def articles(limit: int = Query(50, ge=1, le=200), analyzed: bool | None = None):
    return list_articles(limit=limit, analyzed=analyzed)


@app.post("/api/analyze")
def analyze(limit: int = Query(10, ge=1, le=50)):
    try:
        return analyze_pending(limit=limit)
    except AnalysisBatchError as exc:
        logger.error("Analysis request failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail={"message": str(exc), **exc.counts},
        ) from exc
    except LLMNotConfiguredError as exc:
        logger.error("Analysis request failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Analysis request failed")
        raise HTTPException(
            status_code=502,
            detail=f"LLM analysis failed: {str(exc)[:300]}",
        ) from exc


@app.post("/api/briefings/generate")
def generate():
    try:
        return generate_briefing()
    except ValueError as exc:
        if str(exc).startswith("No analyzed articles available"):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        logger.exception("Daily briefing returned an invalid result")
        raise HTTPException(
            status_code=502,
            detail=f"Briefing generation failed: {str(exc)[:300]}",
        ) from exc
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Daily briefing request failed")
        raise HTTPException(
            status_code=502,
            detail=f"Briefing generation failed: {str(exc)[:300]}",
        ) from exc


@app.get("/api/briefings")
def briefings(limit: int = Query(10, ge=1, le=50)):
    return list_briefings(limit)


@app.get("/api/topics")
def topics(
    period: TopicPeriod = "today",
    search: str = Query("", max_length=100),
):
    return list_topics(period=period, search=search)


@app.get("/api/topics/{slug}")
def topic(
    slug: str,
    period: TopicPeriod = "7d",
    sort: ArticleSort = "latest",
):
    result = get_topic_detail(slug, period=period, sort=sort)
    if not result:
        raise HTTPException(status_code=404, detail="Topic not found")
    return result


@app.post("/api/topics/{slug}/brief")
def topic_brief(slug: str, period: TopicPeriod = "7d"):
    try:
        return generate_topic_briefing(slug, period=period)
    except ValueError as exc:
        if str(exc) == "Topic not found":
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if str(exc).startswith("There are not enough analyzed articles"):
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        logger.exception("Topic briefing returned an invalid result for %s", slug)
        raise HTTPException(
            status_code=502,
            detail=f"Topic briefing failed: {str(exc)[:300]}",
        ) from exc
    except LLMNotConfiguredError as exc:
        logger.error("Topic briefing request failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Topic briefing request failed for %s", slug)
        raise HTTPException(
            status_code=502,
            detail=f"Topic briefing failed: {str(exc)[:300]}",
        ) from exc


@app.get("/api/important")
def important(
    period: TopicPeriod = "today",
    limit: int = Query(6, ge=1, le=20),
):
    return list_important_articles(period=period, limit=limit)


@app.get("/api/briefings/{briefing_id}")
def briefing(briefing_id: int):
    result = get_briefing(briefing_id)
    if not result:
        raise HTTPException(status_code=404, detail="Briefing not found")
    return result


@app.get("/api/preferences")
def preferences():
    return {"interests": get_interests()}


@app.put("/api/preferences")
def save_preferences(payload: PreferencesUpdate):
    return {"interests": update_interests(payload.interests)}
