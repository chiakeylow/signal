"""Reader preference operations."""

import json

from .db import get_connection
from .db import preferences as preferences_db


def get_interests():
    with get_connection() as connection:
        row = preferences_db.get(connection)
    return json.loads(row["interests_json"]) if row else []


def update_interests(interests):
    cleaned = []
    seen = set()

    for interest in interests:
        value = interest.strip()[:100]
        key = value.casefold()
        if value and key not in seen:
            cleaned.append(value)
            seen.add(key)

    serialized = json.dumps(cleaned, ensure_ascii=False)
    with get_connection() as connection:
        preferences_db.save(connection, serialized)

    return cleaned
