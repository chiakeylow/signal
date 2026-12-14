import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

logger = logging.getLogger(__name__)


DEFAULT_FEEDS = [
    {
        "name": "BBC World",
        "url": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "category": "World",
    },
    {
        "name": "BBC Technology",
        "url": "https://feeds.bbci.co.uk/news/technology/rss.xml",
        "category": "Technology",
    },
    {
        "name": "TechCrunch",
        "url": "https://techcrunch.com/feed/",
        "category": "Technology",
    },
    {
        "name": "The Verge",
        "url": "https://www.theverge.com/rss/index.xml",
        "category": "Technology",
    },
    {
        "name": "Ars Technica",
        "url": "https://feeds.arstechnica.com/arstechnica/index",
        "category": "Technology",
    },
    {
        "name": "Hacker News",
        "url": "https://hnrss.org/frontpage",
        "category": "Developer Community",
    },
    {
        "name": "AWS News Blog",
        "url": "https://aws.amazon.com/blogs/aws/feed/",
        "category": "Cloud",
    },
    {
        "name": "Kubernetes Blog",
        "url": "https://kubernetes.io/feed.xml",
        "category": "Cloud & DevOps",
    },
    {
        "name": "The Guardian World",
        "url": "https://www.theguardian.com/world/rss",
        "category": "World",
    },
]


def _load_feeds():
    raw = os.getenv("RSS_FEEDS_JSON", "").strip()
    if not raw:
        return DEFAULT_FEEDS
    try:
        data = json.loads(raw)
        if not isinstance(data, list):
            raise TypeError("RSS_FEEDS_JSON must be a JSON array")
        cleaned = []
        for item in data:
            if (
                not isinstance(item, dict)
                or not item.get("name")
                or not item.get("url")
            ):
                continue
            cleaned.append(
                {
                    "name": str(item["name"]),
                    "url": str(item["url"]),
                    "category": str(item.get("category", "General")),
                }
            )
        return cleaned or DEFAULT_FEEDS
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        logger.warning("Ignoring invalid RSS_FEEDS_JSON: %s", exc)
        return DEFAULT_FEEDS


@dataclass(frozen=True)
class Settings:
    database_path: str = os.getenv("DATABASE_PATH", "./data/signal.db")
    llm_provider: str = os.getenv("LLM_PROVIDER", "deepseek").lower()
    deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    deepseek_base_url: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
    llm_model: str = os.getenv("LLM_MODEL", "qwen2.5:7b")
    feeds: tuple = field(default_factory=lambda: tuple(_load_feeds()))
    enable_scheduler: bool = os.getenv("ENABLE_SCHEDULER", "true").lower() == "true"
    collect_interval_minutes: int = int(os.getenv("COLLECT_INTERVAL_MINUTES", "30"))
    daily_briefing_hour: int = int(os.getenv("DAILY_BRIEFING_HOUR", "8"))
    daily_briefing_minute: int = int(os.getenv("DAILY_BRIEFING_MINUTE", "0"))
    hot_topic_very_hot: int = int(os.getenv("HOT_TOPIC_VERY_HOT", "80"))
    hot_topic_trending: int = int(os.getenv("HOT_TOPIC_TRENDING", "60"))
    hot_topic_active: int = int(os.getenv("HOT_TOPIC_ACTIVE", "40"))
    app_timezone: str = os.getenv("APP_TIMEZONE", "Asia/Singapore")
    cors_origins: tuple = tuple(
        x.strip()
        for x in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if x.strip()
    )


settings = Settings()
