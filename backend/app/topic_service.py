"""Topic normalization, classification links, and topic read operations."""

import json
import re
import unicodedata
from difflib import SequenceMatcher

from .config import settings
from .db import get_connection
from .db import article_entities as article_entities_db
from .db import article_topics as article_topics_db
from .db import articles as article_db
from .db import topic_briefings as topic_briefings_db
from .db import topics as topics_db
from .topic_metrics_service import recalculate_topic_metrics
from .topic_time import normalize_period, period_window

TOPIC_NAME_LIMIT = 100
ENTITY_NAME_LIMIT = 120
TOPIC_MATCH_THRESHOLD = 0.93


def heat_label(score):
    if score >= settings.hot_topic_very_hot:
        return "Very Hot"
    if score >= settings.hot_topic_trending:
        return "Trending"
    if score >= settings.hot_topic_active:
        return "Active"
    return "Quiet"


def normalize_topic(name):
    normalized = unicodedata.normalize("NFKC", str(name or "")).casefold().strip()
    normalized = re.sub(r"\bartificial intelligence\b", "ai", normalized)
    normalized = re.sub(r"[^\w]+", " ", normalized, flags=re.UNICODE)
    return re.sub(r"\s+", " ", normalized).strip()


def slugify(name):
    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return re.sub(r"-+", "-", slug) or "topic"


def _find_existing_topic(connection, normalized_name):
    exact = topics_db.find_by_normalized_name(connection, normalized_name)
    if exact:
        return dict(exact)

    candidates = topics_db.list_candidates(connection)
    for candidate in candidates:
        similarity = SequenceMatcher(
            None, normalized_name, candidate["normalized_name"]
        ).ratio()
        if similarity >= TOPIC_MATCH_THRESHOLD:
            return dict(candidate)
    return None


def _unique_slug(connection, base_slug):
    slug = base_slug
    suffix = 2
    while topics_db.slug_exists(connection, slug):
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    return slug


def get_or_create_topic(connection, name, description=""):
    clean_name = re.sub(r"\s+", " ", str(name or ""))
    clean_name = clean_name.strip(" \t\r\n,.;:#")[:TOPIC_NAME_LIMIT]
    normalized_name = normalize_topic(clean_name)
    if not normalized_name:
        return None

    topic = _find_existing_topic(connection, normalized_name)
    if topic:
        return topic

    slug = _unique_slug(connection, slugify(clean_name))
    return topics_db.create(
        connection, clean_name, normalized_name, slug, str(description)[:500]
    )


def replace_article_classification(connection, article_id, topics, entities):
    article_topics_db.delete_for_article(connection, article_id)
    article_entities_db.delete_for_article(connection, article_id)

    seen_topic_ids = set()
    for item in topics:
        if isinstance(item, dict):
            name = item.get("name", "")
            confidence = item.get("confidence", 0.5)
        else:
            name = item
            confidence = 0.5

        topic = get_or_create_topic(connection, name)
        if not topic or topic["id"] in seen_topic_ids:
            continue

        seen_topic_ids.add(topic["id"])
        article_topics_db.link(
            connection, article_id, topic["id"], max(0.0, min(1.0, float(confidence)))
        )

    for entity in entities:
        if isinstance(entity, str):
            name, entity_type = entity.strip(), "unknown"
        elif isinstance(entity, dict):
            name = str(entity.get("name", "")).strip()
            entity_type = str(entity.get("type", "unknown"))[:40]
        else:
            continue

        if name:
            article_entities_db.add_if_missing(
                connection, article_id, name[:ENTITY_NAME_LIMIT], entity_type
            )


def list_topics(period="today", search=""):
    period = normalize_period(period)
    search = (search or "").strip()
    recalculate_topic_metrics(period)

    with get_connection() as connection:
        rows = topics_db.list_for_period(connection, period, search)
    return [
        {**dict(row), "heat_label": heat_label(row["hotness_score"])} for row in rows
    ]


def list_important_articles(period="today", limit=8):
    window = period_window(period)
    start = window.start.isoformat() if window.start else None
    bounded_limit = max(1, min(int(limit), 20))

    with get_connection() as connection:
        rows = topics_db.important_articles(
            connection, start, window.end.isoformat(), bounded_limit
        )
    return [dict(row) for row in rows]


def get_topic_detail(slug, period="today", sort="latest"):
    period = normalize_period(period)
    window = period_window(period)
    start = window.start.isoformat() if window.start else None
    sort_order = {
        "latest": "COALESCE(article.published_at, article.collected_at) DESC",
        "important": (
            "COALESCE(analysis.importance_score, 0) DESC, "
            "COALESCE(article.published_at, article.collected_at) DESC"
        ),
        "relevant": (
            "COALESCE(analysis.relevance_score, 0) DESC, "
            "COALESCE(article.published_at, article.collected_at) DESC"
        ),
    }.get(sort, "COALESCE(article.published_at, article.collected_at) DESC")

    with get_connection() as connection:
        topic = topics_db.by_slug_for_period(connection, period, slug)
        if not topic:
            return None

        rows = topics_db.articles_for_topic(
            connection, topic["id"], start, window.end.isoformat(), sort_order
        )
        articles = []
        for row in rows:
            article = dict(row)
            article["key_points"] = json.loads(article.pop("key_points_json") or "[]")
            articles.append(article)

        entity_rows = article_entities_db.for_topic(connection, topic["id"], 12)
        briefing_rows = topic_briefings_db.for_topic(connection, topic["id"], 10)

    topic_data = dict(topic)
    topic_data["heat_label"] = heat_label(topic_data["hotness_score"] or 0)
    briefings = [
        {**dict(row), "content": json.loads(row["content_json"])}
        for row in briefing_rows
    ]
    return {
        "topic": topic_data,
        "articles": articles,
        "entities": [dict(row) for row in entity_rows],
        "briefings": briefings,
    }


def legacy_topic_backfill():
    """Link old records to their feed categories and analysis tags."""
    with get_connection() as connection:
        rows = article_topics_db.legacy_articles(connection)
        for row in rows:
            names = []
            if row["category"]:
                names.append((row["category"], 0.35))
            try:
                tags = json.loads(row["tags_json"] or "[]")
            except (TypeError, ValueError):
                tags = []
            names.extend((tag, 0.45) for tag in tags if isinstance(tag, str))

            for name, confidence in names:
                topic = get_or_create_topic(connection, name)
                if not topic:
                    continue
                article_topics_db.link_if_missing(
                    connection, row["id"], topic["id"], confidence
                )


def link_fallback_topics(article_ids):
    ids = list(dict.fromkeys(int(article_id) for article_id in article_ids))
    if not ids:
        return

    with get_connection() as connection:
        rows = article_db.by_ids_for_fallback(connection, ids)
        for row in rows:
            topic = get_or_create_topic(connection, row["category"] or "General")
            if topic:
                article_topics_db.link_if_missing(connection, row["id"], topic["id"], 0.2)
