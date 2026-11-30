
from datetime import datetime, timezone
from pymongo import DESCENDING

from backend.database.connection import db
from backend.schemas.alert import Alert


alerts_collection = db["alerts"]


def insert_alert(alert: Alert) -> str:
    """Insert an alert into MongoDB."""

    alert_data = alert.model_dump()

    result = alerts_collection.insert_one(alert_data)

    return str(result.inserted_id)


def get_alerts(status: str = None, limit: int = 50) -> list:
    """Retrieve alerts, optionally filtered by status."""

    query = {}

    if status:
        query["status"] = status

    alerts = alerts_collection.find(query).sort(
        "created_at", DESCENDING
    ).limit(limit)

    results = []

    for alert in alerts:
        alert["_id"] = str(alert["_id"])
        results.append(alert)

    return results


def update_alert_status(alert_id: str, status: str) -> bool:
    """Update an alert status."""

    allowed_statuses = ["active", "acknowledged", "resolved"]

    if status not in allowed_statuses:
        raise ValueError("Invalid alert status")

    update_data = {"status": status}

    if status == "resolved":
        update_data["resolved_at"] = datetime.now(timezone.utc)
    else:
        update_data["resolved_at"] = None

    from bson import ObjectId
    from bson.errors import InvalidId

    try:
        object_id = ObjectId(alert_id)
    except InvalidId:
        return False

    result = alerts_collection.update_one(
        {"_id": object_id},
        {"$set": update_data}
    )

    return result.modified_count > 0
