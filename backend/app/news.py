"""RSS collection and article listing workflows."""

import json
import logging
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import feedparser

from .config import settings
from .db import get_connection
from .db import articles as article_db
from .db import sources as source_db
from .topic_metrics_service import recalculate_topic_metrics
from .topic_service import link_fallback_topics

logger = logging.getLogger(__name__)

RSS_USER_AGENT = "SIGNAL-TopicIntelligence/1.0 (RSS reader)"
MAX_ENTRIES_PER_FEED = 60
MAX_ARTICLE_CONTENT_LENGTH = 12_000
MAX_ANALYSIS_BATCH_SIZE = 50

def _clean_html(value):
    text = re.sub(r"<script[\s\S]*?</script>", " ", value or "", flags=re.IGNORECASE)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;|&#160;", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"&amp;", "&", text, flags=re.IGNORECASE)
    text = re.sub(r"&quot;", '"', text, flags=re.IGNORECASE)
    text = re.sub(r"&#39;|&apos;", "'", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def _published_at(entry):
    value = entry.get("published") or entry.get("updated")
    if not value:
        return None
    try:
        published_at = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return value
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=UTC)
    return published_at.astimezone(UTC).isoformat()


def seed_sources():
    with get_connection() as connection:
        for feed in settings.feeds:
            source_db.upsert(
                connection, feed["name"], feed["url"], feed.get("category", "General")
            )


def list_sources():
    with get_connection() as connection:
        rows = source_db.list_all(connection)
    return [dict(row) for row in rows]


def _collect_source(source):
    parsed_feed = feedparser.parse(
        source["url"],
        request_headers={"User-Agent": RSS_USER_AGENT},
    )
    if parsed_feed.bozo and not parsed_feed.entries:
        raise RuntimeError(str(parsed_feed.bozo_exception))

    fetched_count = 0
    inserted_ids = []
    with get_connection() as connection:
        for entry in parsed_feed.entries[:MAX_ENTRIES_PER_FEED]:
            title = _clean_html(entry.get("title", ""))
            url = (entry.get("link") or "").strip()
            if not title or not url:
                continue

            summary = entry.get("summary", "")
            if not summary and entry.get("content"):
                summary = entry["content"][0].get("value", "")
            content = _clean_html(summary)[:MAX_ARTICLE_CONTENT_LENGTH]
            fetched_count += 1

            cursor = article_db.insert(
                connection,
                source_id=source["id"],
                title=title,
                url=url,
                content=content,
                published_at=_published_at(entry),
                collected_at=datetime.now(UTC).isoformat(),
                category=source["category"],
            )
            if cursor.rowcount:
                inserted_ids.append(cursor.lastrowid)

    return fetched_count, inserted_ids


def _analysis_result(inserted_ids):
    result = {"processed": 0, "successful": 0, "failed": 0, "skipped": 0, "results": []}
    if not inserted_ids:
        return result, None

    from .ai_service import analyze_pending

    try:
        result = analyze_pending(
            limit=min(len(inserted_ids), MAX_ANALYSIS_BATCH_SIZE),
            article_ids=inserted_ids,
        )
        return result, None
    # Collection should report per-batch failures without hiding the cause.
    except Exception as exc:  # noqa: BLE001
        error = str(exc)[:300]
        counts = getattr(exc, "counts", None)
        if counts:
            result.update(counts)
            result["processed"] = counts.get("successful", 0) + counts.get("failed", 0)
        else:
            result["skipped"] = min(len(inserted_ids), MAX_ANALYSIS_BATCH_SIZE)
        logger.error("Automatic analysis after collection failed: %s", error)
        return result, error


def collect_news():
    seed_sources()
    source_results = []
    inserted_ids = []
    fetched_total = 0

    for source in list_sources():
        if not source["enabled"]:
            continue
        try:
            fetched_count, source_inserted_ids = _collect_source(source)
        # A bad feed should not prevent collection from the other sources.
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not collect RSS feed %s: %s", source["name"], exc)
            source_results.append(
                {
                    "source": source["name"],
                    "fetched": 0,
                    "inserted": 0,
                    "error": str(exc)[:300],
                }
            )
            continue

        fetched_total += fetched_count
        inserted_ids.extend(source_inserted_ids)
        source_results.append(
            {
                "source": source["name"],
                "fetched": fetched_count,
                "inserted": len(source_inserted_ids),
                "error": None,
            }
        )

    analysis, analysis_error = _analysis_result(inserted_ids)
    failed_ids = [
        item["article_id"]
        for item in analysis.get("results", [])
        if item.get("status") == "error"
    ]
    if analysis_error:
        link_fallback_topics(inserted_ids)
    elif failed_ids:
        link_fallback_topics(failed_ids)

    recalculate_topic_metrics("today")
    return {
        "fetched": fetched_total,
        "inserted": len(inserted_ids),
        "sources": source_results,
        "analysis": analysis,
        "analysis_error": analysis_error,
    }


def list_articles(limit=50, analyzed=None):
    limit = max(1, min(int(limit), 200))
    with get_connection() as connection:
        rows = article_db.list_articles(connection, analyzed, limit)

    articles = []
    for row in rows:
        article = dict(row)
        for column in ("key_points_json", "tags_json"):
            value = article.pop(column, None)
            article[column.removesuffix("_json")] = json.loads(value or "[]")
        articles.append(article)
    return articles
