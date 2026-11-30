
from pymongo import DESCENDING

from backend.database.connection import db
from backend.schemas.metric import Metric


metrics_collection = db["metrics"]


def insert_metric(metric: Metric) -> str:
    """Insert a metric into MongoDB."""

    metric_data = metric.model_dump()

    result = metrics_collection.insert_one(metric_data)

    return str(result.inserted_id)


def get_metrics_by_resource(resource_id: str, limit: int = 100) -> list:
    """Retrieve metric history for a specific resource."""

    metrics = metrics_collection.find(
        {"resource_id": resource_id}
    ).sort("timestamp", DESCENDING).limit(limit)

    results = []

    for metric in metrics:
        metric["_id"] = str(metric["_id"])
        results.append(metric)

    return results


def get_latest_metrics(limit: int = 20) -> list:
    """Retrieve the latest metrics from all resources."""

    metrics = metrics_collection.find().sort(
        "timestamp", DESCENDING
    ).limit(limit)

    results = []

    for metric in metrics:
        metric["_id"] = str(metric["_id"])
        results.append(metric)

    return results
