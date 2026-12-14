"""Additive SQLite migrations for databases created by earlier app versions."""

LEGACY_INTERESTS_JSON = (
    '["Generative AI","Cloud & DevOps","AI Agents","Software Engineering",'
    '"Python","Kubernetes","AWS"]'
)

ARTICLE_MIGRATIONS = {
    "analysis_status": "TEXT NOT NULL DEFAULT 'pending'",
    "analysis_error": "TEXT",
    "analysis_attempted_at": "TEXT",
}
ANALYSIS_MIGRATIONS = {
    "importance_score": "INTEGER NOT NULL DEFAULT 0",
    "entities_json": "TEXT NOT NULL DEFAULT '[]'",
}


def _ensure_columns(connection, table, migrations):
    columns = {
        row["name"] for row in connection.execute(f"PRAGMA table_info({table})")
    }
    for column, definition in migrations.items():
        if column not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def migrate_existing_database(connection):
    _ensure_columns(connection, "articles", ARTICLE_MIGRATIONS)
    _ensure_columns(connection, "analyses", ANALYSIS_MIGRATIONS)
    connection.execute("UPDATE articles SET analysis_status = 'analyzed' WHERE analyzed = 1")
    connection.execute("""
        UPDATE articles SET analysis_status = 'pending'
        WHERE analyzed = 0 AND analysis_status = 'analyzed'
    """)
    connection.execute("UPDATE articles SET analysis_status = 'pending' WHERE analysis_status = 'processing'")
    connection.execute("""
        CREATE INDEX IF NOT EXISTS idx_articles_analysis_status
        ON articles(analysis_status, analyzed, collected_at)
    """)
    connection.execute("""
        UPDATE analyses
        SET importance_score = MIN(10, MAX(1, ROUND(relevance_score / 10.0)))
        WHERE importance_score = 0
    """)
    connection.execute("INSERT OR IGNORE INTO preferences (id, interests_json) VALUES (1, '[]')")
    connection.execute("""
        UPDATE preferences SET interests_json = '[]'
        WHERE id = 1 AND interests_json = ?
    """, (LEGACY_INTERESTS_JSON,))
