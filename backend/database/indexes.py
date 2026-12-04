from pymongo import ASCENDING
from pymongo.collection import Collection
from pymongo.database import Database
from typing import Any


def create_alert_indexes(collection: Collection[Any]) -> None:
    collection.create_index(
        [
            ("status", ASCENDING),
            ("last_seen", ASCENDING),
        ],
        name="active_alerts_by_last_seen",
    )

    collection.create_index(
        [
            ("container_id", ASCENDING),
            ("status", ASCENDING),
        ],
        name="alerts_by_container",
    )

    collection.create_index(
        [
            ("severity", ASCENDING),
            ("alert_type", ASCENDING),
        ],
        name="alerts_by_severity_and_type",
    )

    collection.create_index(
        [
            ("container_id", ASCENDING),
            ("alert_type", ASCENDING),
        ],
        unique=True,
        partialFilterExpression={"status": "active"},
        name="one_active_alert_per_container_type",
    )


def ensure_metric_history_collection(
    database: Database[Any],
    collection_name: str,
    retention_seconds: int,
) -> Collection[Any]:
    """Create the metric time-series collection once, retaining recent data."""
    if collection_name not in database.list_collection_names():
        database.create_collection(
            collection_name,
            timeseries={
                "timeField": "captured_at",
                "metaField": "container",
                "granularity": "minutes",
            },
            expireAfterSeconds=retention_seconds,
        )
    return database[collection_name]
