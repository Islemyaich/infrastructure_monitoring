
from pymongo import DESCENDING

from backend.database.connection import db
from backend.schemas.event import Event


events_collection = db["events"]


def insert_event(event: Event) -> str:
    """Insert an event into MongoDB."""

    event_data = event.model_dump()

    result = events_collection.insert_one(event_data)

    return str(result.inserted_id)


def get_recent_events(limit: int = 50) -> list:
    """Retrieve the most recent events."""

    events = events_collection.find().sort(
        "timestamp", DESCENDING
    ).limit(limit)

    results = []

    for event in events:
        event["_id"] = str(event["_id"])
        results.append(event)

    return results


def get_events_by_severity(severity: str, limit: int = 50) -> list:
    """Retrieve events filtered by severity."""

    events = events_collection.find(
        {"severity": severity}
    ).sort("timestamp", DESCENDING).limit(limit)

    results = []

    for event in events:
        event["_id"] = str(event["_id"])
        results.append(event)

    return results
