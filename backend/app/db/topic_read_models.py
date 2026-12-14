"""SQL statements used by topic discovery and reporting."""

TOPIC_METRICS = """
    WITH window_articles AS (
        SELECT
            a.id,
            a.source_id,
            article_topic.topic_id,
            COALESCE(analysis.importance_score, 5) AS importance_score
        FROM articles AS a
        JOIN article_topics AS article_topic ON article_topic.article_id = a.id
        LEFT JOIN analyses AS analysis ON analysis.article_id = a.id
        WHERE (? IS NULL OR COALESCE(a.published_at, a.collected_at) >= ?)
          AND COALESCE(a.published_at, a.collected_at) <= ?
    )
    SELECT
        topic.id,
        topic.name,
        topic.slug,
        COUNT(DISTINCT window_article.id) AS article_count,
        COUNT(DISTINCT window_article.source_id) AS source_count,
        AVG(window_article.importance_score) AS avg_importance
    FROM topics AS topic
    LEFT JOIN window_articles AS window_article ON window_article.topic_id = topic.id
    GROUP BY topic.id
"""

PREVIOUS_ARTICLE_COUNT = """
    SELECT COUNT(DISTINCT article.id)
    FROM articles AS article
    JOIN article_topics AS article_topic ON article_topic.article_id = article.id
    WHERE article_topic.topic_id = ?
      AND COALESCE(article.published_at, article.collected_at) >= ?
      AND COALESCE(article.published_at, article.collected_at) < ?
"""

TOPIC_ARTICLE_DATES = """
    SELECT COALESCE(article.published_at, article.collected_at) AS published_at
    FROM articles AS article
    JOIN article_topics AS article_topic ON article_topic.article_id = article.id
    WHERE article_topic.topic_id = ?
      AND (? IS NULL OR COALESCE(article.published_at, article.collected_at) >= ?)
      AND COALESCE(article.published_at, article.collected_at) <= ?
"""

PREVIOUS_METRIC = """
    SELECT hotness_score
    FROM topic_metrics
    WHERE topic_id = ? AND period = ?
"""

UPSERT_METRIC = """
    INSERT INTO topic_metrics (
        topic_id, period, article_count, source_count, hotness_score, trend, calculated_at
    )
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(topic_id, period) DO UPDATE SET
        article_count = excluded.article_count,
        source_count = excluded.source_count,
        hotness_score = excluded.hotness_score,
        trend = excluded.trend,
        calculated_at = excluded.calculated_at
"""

LIST_TOPICS = """
    SELECT
        topic.id,
        topic.name,
        topic.slug,
        topic.description,
        metric.article_count,
        metric.source_count,
        metric.hotness_score,
        metric.trend,
        metric.calculated_at
    FROM topics AS topic
    JOIN topic_metrics AS metric
      ON metric.topic_id = topic.id AND metric.period = ?
    WHERE metric.article_count > 0
      AND (? = '' OR topic.name LIKE ?)
    ORDER BY metric.hotness_score DESC, topic.name COLLATE NOCASE
"""

IMPORTANT_ARTICLES = """
    SELECT
        article.id,
        article.title,
        article.url,
        article.content,
        article.published_at,
        article.collected_at,
        article.analysis_status,
        source.name AS source_name,
        analysis.summary,
        analysis.why_it_matters,
        analysis.importance_score,
        analysis.relevance_score,
        GROUP_CONCAT(DISTINCT topic.name) AS topics
    FROM articles AS article
    LEFT JOIN analyses AS analysis ON analysis.article_id = article.id
    LEFT JOIN sources AS source ON source.id = article.source_id
    LEFT JOIN article_topics AS article_topic ON article_topic.article_id = article.id
    LEFT JOIN topics AS topic ON topic.id = article_topic.topic_id
    WHERE article.analysis_status = 'analyzed'
      AND (? IS NULL OR COALESCE(article.published_at, article.collected_at) >= ?)
      AND COALESCE(article.published_at, article.collected_at) <= ?
    GROUP BY article.id
    ORDER BY COALESCE(analysis.importance_score, 0) DESC,
             COALESCE(article.published_at, article.collected_at) DESC
    LIMIT ?
"""

TOPIC_BY_SLUG = """
    SELECT
        topic.*,
        metric.article_count,
        metric.source_count,
        metric.hotness_score,
        metric.trend,
        metric.calculated_at
    FROM topics AS topic
    LEFT JOIN topic_metrics AS metric
      ON metric.topic_id = topic.id AND metric.period = ?
    WHERE topic.slug = ?
"""

TOPIC_ARTICLES = """
    SELECT
        article.id,
        article.title,
        article.url,
        article.content,
        article.published_at,
        article.collected_at,
        article.category,
        source.name AS source_name,
        article.analysis_status,
        analysis.summary,
        analysis.relevance_score,
        analysis.importance_score,
        analysis.why_it_matters,
        analysis.key_points_json
    FROM article_topics AS article_topic
    JOIN articles AS article ON article.id = article_topic.article_id
    LEFT JOIN sources AS source ON source.id = article.source_id
    LEFT JOIN analyses AS analysis ON analysis.article_id = article.id
    WHERE article_topic.topic_id = ?
      AND (? IS NULL OR COALESCE(article.published_at, article.collected_at) >= ?)
      AND COALESCE(article.published_at, article.collected_at) <= ?
    ORDER BY {order_by}
    LIMIT ?
"""

TOPIC_ENTITIES = """
    SELECT
        entity.entity_name,
        entity.entity_type,
        COUNT(*) AS mentions
    FROM article_entities AS entity
    JOIN article_topics AS article_topic ON article_topic.article_id = entity.article_id
    WHERE article_topic.topic_id = ?
    GROUP BY entity.entity_name, entity.entity_type
    ORDER BY mentions DESC
    LIMIT ?
"""

TOPIC_BRIEFINGS = """
    SELECT id, period, period_start, period_end, content_json, created_at
    FROM topic_briefings
    WHERE topic_id = ?
    ORDER BY id DESC
    LIMIT ?
"""

LEGACY_ARTICLES = """
    SELECT article.id, article.category, analysis.tags_json
    FROM articles AS article
    LEFT JOIN analyses AS analysis ON analysis.article_id = article.id
    WHERE NOT EXISTS (
        SELECT 1
        FROM article_topics AS article_topic
        WHERE article_topic.article_id = article.id
    )
"""

