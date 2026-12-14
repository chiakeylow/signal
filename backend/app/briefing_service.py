"""Daily and topic briefing generation workflows."""

import json
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from .config import settings
from .db import get_connection
from .db import briefings as briefing_db
from .db import topic_briefings as topic_briefing_db
from .db import topics as topic_db
from .llm import chat_json
from .news import list_articles
from .preferences_service import get_interests
from .topic_service import get_topic_detail
from .topic_time import normalize_period, period_window

BRIEFING_SYSTEM = """
You are an accurate personal news editor.
Create a useful daily briefing using only the supplied analyzed article records.
Do not add facts, claims, or predictions that are not supported by the records.
Avoid duplicate stories. Keep each item concise and preserve its article_id.
Return JSON:
{
  "intro": "A short opening paragraph",
  "top_stories": [
    {
      "article_id": 1,
      "headline": "Short headline",
      "summary": "What happened",
      "why_it_matters": "Why the reader should care",
      "watch_next": "What development to watch, phrased cautiously"
    }
  ],
  "themes": ["theme 1", "theme 2"],
  "closing_note": "Short closing note"
}
Select up to 5 stories. If fewer than 5 are useful, return fewer.
"""

TOPIC_BRIEFING_SYSTEM = """
You are a careful intelligence editor. Write a topic briefing using only the supplied analyzed articles.
Do not invent events, numbers, quotes, or facts. Cite claims with source article IDs in source_article_ids.
Return valid JSON with these keys:
executive_summary (string), major_developments (array of objects with headline, detail, source_article_ids),
important_companies_and_people (array), key_events (array of objects with event, source_article_ids),
why_this_matters (string), opportunities_and_risks (array of objects with type, detail, source_article_ids),
what_to_watch_next (array of strings), source_articles (array of article_id, title, source, url).
"""


def _validate_topic_briefing(content, allowed_article_ids):
    required = (
        "executive_summary",
        "major_developments",
        "important_companies_and_people",
        "key_events",
        "why_this_matters",
        "opportunities_and_risks",
        "what_to_watch_next",
        "source_articles",
    )
    if not isinstance(content, dict) or any(key not in content for key in required):
        raise ValueError(
            "The model returned an incomplete topic briefing. Please try again."
        )

    list_fields = (
        "major_developments",
        "important_companies_and_people",
        "key_events",
        "opportunities_and_risks",
        "what_to_watch_next",
        "source_articles",
    )
    for field in list_fields:
        if not isinstance(content[field], list):
            raise TypeError(
                f"The model returned an invalid {field} list. Please try again."
            )

    for field in ("major_developments", "key_events", "opportunities_and_risks"):
        for item in content[field]:
            source_ids = (
                item.get("source_article_ids") if isinstance(item, dict) else None
            )
            if not isinstance(source_ids, list):
                raise TypeError(
                    f"The model returned a {field} item without source references. Please try again."
                )
            if any(source_id not in allowed_article_ids for source_id in source_ids):
                raise ValueError(
                    f"The model returned an unknown source reference in {field}. Please try again."
                )

    for item in content["source_articles"]:
        if (
            not isinstance(item, dict)
            or item.get("article_id") not in allowed_article_ids
        ):
            raise ValueError(
                "The model returned an unknown source reference. Please try again."
            )
    return content


def generate_topic_briefing(slug, period="7d"):
    period = normalize_period(period, default="7d")
    detail = get_topic_detail(slug, period=period, sort="important")
    if not detail:
        raise ValueError("Topic not found")

    articles = [
        article
        for article in detail["articles"]
        if article["analysis_status"] == "analyzed" and article["summary"]
    ]
    if len(articles) < 2:
        raise ValueError(
            "There are not enough analyzed articles for this topic briefing yet."
        )

    source_records = [
        {
            "article_id": article["id"],
            "title": article["title"],
            "source": article["source_name"],
            "url": article["url"],
            "published_at": article["published_at"],
            "summary": article["summary"],
            "why_it_matters": article["why_it_matters"],
            "importance_score": article["importance_score"],
        }
        for article in articles[:40]
    ]
    prompt = (
        f"Topic: {detail['topic']['name']}\n"
        f"Period: {period}\n\nSource records:\n"
        f"{json.dumps(source_records, ensure_ascii=False)}"
    )
    response = chat_json(TOPIC_BRIEFING_SYSTEM, prompt, max_tokens=3000)
    allowed_ids = {record["article_id"] for record in source_records}
    content = _validate_topic_briefing(response, allowed_ids)

    now = datetime.now(UTC)
    window = period_window(period, now)
    with get_connection() as connection:
        topic = topic_db.find_by_slug(connection, slug)
        cursor = topic_briefing_db.create(
            connection,
            topic_id=topic["id"],
            period=period,
            period_start=window.start.isoformat() if window.start else None,
            period_end=window.end.isoformat(),
            content_json=json.dumps(content, ensure_ascii=False),
            created_at=now.isoformat(),
        )

    return {
        "id": cursor.lastrowid,
        "topic": detail["topic"]["name"],
        "period": period,
        "content": content,
        "created_at": now.isoformat(),
    }


def _daily_briefing_articles():
    articles = list_articles(limit=100, analyzed=True)
    if not articles:
        raise ValueError(
            "No analyzed articles available. Collect and analyze news first."
        )

    briefing_records = [
        {
            "article_id": article["id"],
            "title": article["title"],
            "source": article["source_name"],
            "url": article["url"],
            "published_at": article["published_at"],
            "summary": article["summary"],
            "why_it_matters": article["why_it_matters"],
            "relevance_score": article["relevance_score"],
            "key_points": article["key_points"],
        }
        for article in articles
    ]
    return briefing_records


def _validate_daily_briefing(content, allowed_article_ids):
    if not isinstance(content, dict):
        raise TypeError("The model returned an invalid daily briefing.")
    if not isinstance(content.get("intro"), str):
        raise TypeError("The model returned an invalid daily briefing introduction.")
    if not isinstance(content.get("top_stories"), list) or not isinstance(
        content.get("themes", []), list
    ):
        raise TypeError("The model returned invalid daily briefing sections.")

    for story in content["top_stories"]:
        if (
            not isinstance(story, dict)
            or story.get("article_id") not in allowed_article_ids
        ):
            raise ValueError(
                "The model returned an unknown daily briefing article reference."
            )
    return content


def generate_briefing():
    interests = get_interests()
    briefing_records = _daily_briefing_articles()
    local_date = datetime.now(ZoneInfo(settings.app_timezone)).date()
    prompt = f"""
Reader interests: {json.dumps(interests, ensure_ascii=False)}
Date: {local_date.isoformat()}

Analyzed news records:
{json.dumps(briefing_records, ensure_ascii=False)}
"""
    response = chat_json(BRIEFING_SYSTEM, prompt, max_tokens=2500)
    allowed_ids = {article["article_id"] for article in briefing_records}
    content = _validate_daily_briefing(response, allowed_ids)

    created_at = datetime.now(UTC).isoformat()
    title = f"Your Daily Briefing — {local_date.isoformat()}"
    with get_connection() as connection:
        cursor = briefing_db.create(
            connection,
            title=title,
            content_json=json.dumps(content, ensure_ascii=False),
            created_at=created_at,
        )

    return {
        "id": cursor.lastrowid,
        "title": title,
        "content": content,
        "created_at": created_at,
    }


def _deserialize_briefing(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "content": json.loads(row["content_json"]),
        "created_at": row["created_at"],
    }


def list_briefings(limit=10):
    limit = max(1, min(int(limit), 50))
    with get_connection() as connection:
        rows = briefing_db.list_recent(connection, limit)
    return [_deserialize_briefing(row) for row in rows]


def get_briefing(briefing_id):
    with get_connection() as connection:
        row = briefing_db.get(connection, briefing_id)
    return _deserialize_briefing(row) if row else None
