"""Table definitions. Each table's schema is maintained in its own module."""

from .analyses import SCHEMA as ANALYSES_SCHEMA
from .article_entities import SCHEMA as ARTICLE_ENTITIES_SCHEMA
from .article_topics import SCHEMA as ARTICLE_TOPICS_SCHEMA
from .articles import SCHEMA as ARTICLES_SCHEMA
from .briefings import SCHEMA as BRIEFINGS_SCHEMA
from .preferences import SCHEMA as PREFERENCES_SCHEMA
from .sources import SCHEMA as SOURCES_SCHEMA
from .topic_briefings import SCHEMA as TOPIC_BRIEFINGS_SCHEMA
from .topic_metrics import SCHEMA as TOPIC_METRICS_SCHEMA
from .topics import SCHEMA as TOPICS_SCHEMA

SCHEMA_SQL = "\n".join(
    (
        SOURCES_SCHEMA,
        ARTICLES_SCHEMA,
        ANALYSES_SCHEMA,
        BRIEFINGS_SCHEMA,
        PREFERENCES_SCHEMA,
        TOPICS_SCHEMA,
        ARTICLE_TOPICS_SCHEMA,
        ARTICLE_ENTITIES_SCHEMA,
        TOPIC_METRICS_SCHEMA,
        TOPIC_BRIEFINGS_SCHEMA,
    )
)
