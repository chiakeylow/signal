"""Database operations for collected articles and their analysis state."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER,
    title TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    content TEXT NOT NULL DEFAULT '',
    published_at TEXT,
    collected_at TEXT NOT NULL,
    category TEXT,
    analyzed INTEGER NOT NULL DEFAULT 0,
    analysis_status TEXT NOT NULL DEFAULT 'pending',
    analysis_error TEXT,
    analysis_attempted_at TEXT,
    FOREIGN KEY(source_id) REFERENCES sources(id)
);
"""

INSERT = """
INSERT OR IGNORE INTO articles
    (source_id, title, url, content, published_at, collected_at, category)
VALUES (?, ?, ?, ?, ?, ?, ?)
"""
LIST = """
SELECT article.id, article.title, article.url, article.content,
       article.published_at, article.collected_at, article.category,
       article.analyzed, article.analysis_status, article.analysis_error,
       source.name AS source_name, analysis.summary,
       analysis.relevance_score, analysis.importance_score,
       analysis.why_it_matters, analysis.key_points_json, analysis.tags_json
FROM articles AS article
LEFT JOIN sources AS source ON source.id = article.source_id
LEFT JOIN analyses AS analysis ON analysis.article_id = article.id
"""
CANDIDATES = """
SELECT id, title, url, content, category FROM articles
WHERE analysis_status IN ('pending', 'failed') AND analyzed = 0
ORDER BY collected_at DESC LIMIT ?
"""
BY_IDS = """
SELECT id, title, url, content, category FROM articles
WHERE id IN ({placeholders}) ORDER BY collected_at DESC
"""
FALLBACK_BY_IDS = """
SELECT id, category FROM articles WHERE id IN ({placeholders})
"""
CLAIM = """
UPDATE articles
SET analysis_status = 'processing', analysis_error = NULL, analysis_attempted_at = ?
WHERE id = ? AND analyzed = 0 AND analysis_status IN ('pending', 'failed')
"""
MARK_ANALYZED = """
UPDATE articles SET analyzed = 1, analysis_status = 'analyzed', analysis_error = NULL
WHERE id = ?
"""
RESET_STATUS = """
UPDATE articles SET analysis_status = 'pending'
WHERE id = ? AND analysis_status = 'processing'
"""
MARK_FAILED = "UPDATE articles SET analysis_status = 'failed', analysis_error = ? WHERE id = ?"


def insert(
    connection,
    *,
    source_id,
    title,
    url,
    content,
    published_at,
    collected_at,
    category,
):
    values = (source_id, title, url, content, published_at, collected_at, category)
    return connection.execute(INSERT, values)


def list_articles(connection, analyzed, limit):
    query = LIST
    params = []
    if analyzed is not None:
        query += " WHERE article.analyzed = ?"
        params.append(int(bool(analyzed)))
    query += " ORDER BY COALESCE(article.published_at, article.collected_at) DESC LIMIT ?"
    params.append(limit)
    return connection.execute(query, params).fetchall()


def analysis_candidates(connection, limit):
    return connection.execute(CANDIDATES, (limit,)).fetchall()


def by_ids_for_analysis(connection, ids):
    placeholders = ", ".join("?" for _ in ids)
    return connection.execute(BY_IDS.format(placeholders=placeholders), ids).fetchall()


def by_ids_for_fallback(connection, ids):
    placeholders = ", ".join("?" for _ in ids)
    return connection.execute(
        FALLBACK_BY_IDS.format(placeholders=placeholders), ids
    ).fetchall()


def claim_analysis(connection, article_id, attempted_at):
    return connection.execute(CLAIM, (attempted_at, article_id))


def mark_analyzed(connection, article_id):
    connection.execute(MARK_ANALYZED, (article_id,))


def reset_analysis_status(connection, article_id):
    connection.execute(RESET_STATUS, (article_id,))


def mark_analysis_failed(connection, article_id, error):
    connection.execute(MARK_FAILED, (error, article_id))
