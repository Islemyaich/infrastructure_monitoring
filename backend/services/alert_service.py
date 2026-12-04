from datetime import datetime, timezone
from typing import Any, Mapping

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AlertService:
    def __init__(self, collection: Any):
        self.collection = collection

    def create_alert(
        self,
        container_id: str,
        container_name: str,
        alert_type: str,
        severity: str,
        metric: str,
        current_value: float,
        threshold: float,
        message: str,
    ) -> Mapping[str, Any]:
        now = utc_now()
        document = {
            "container_id": container_id,
            "container_name": container_name,
            "alert_type": alert_type,
            "severity": severity,
            "metric": metric,
            "current_value": current_value,
            "threshold": threshold,
            "status": "active",
            "message": message,
            "first_seen": now,
            "last_seen": now,
            "resolved_at": None,
        }

        try:
            result = self.collection.insert_one(document)
        except DuplicateKeyError:
            existing = self.collection.find_one(
                {
                    "container_id": container_id,
                    "alert_type": alert_type,
                    "status": "active",
                }
            )
            if existing is None:
                raise

            return self.update_alert(
                existing["_id"],
                severity=severity,
                current_value=current_value,
                threshold=threshold,
                message=message,
                container_name=container_name,
            )

        document["_id"] = result.inserted_id
        return document

    def update_alert(
        self,
        alert_id: Any,
        *,
        severity: str,
        current_value: float,
        threshold: float,
        message: str,
        container_name: str | None = None,
    ) -> Mapping[str, Any] | None:
        object_id = self._to_object_id(alert_id)
        updates: dict[str, Any] = {
            "severity": severity,
            "current_value": current_value,
            "threshold": threshold,
            "message": message,
            "status": "active",
            "last_seen": utc_now(),
            "resolved_at": None,
        }

        if container_name is not None:
            updates["container_name"] = container_name

        return self.collection.find_one_and_update(
            {"_id": object_id, "status": "active"},
            {"$set": updates},
            return_document=True,
        )

    def resolve_alert(
        self,
        alert_id: Any,
        message: str | None = None,
    ) -> Mapping[str, Any] | None:
        object_id = self._to_object_id(alert_id)
        updates: dict[str, Any] = {
            "status": "resolved",
            "resolved_at": utc_now(),
        }

        if message is not None:
            updates["message"] = message

        return self.collection.find_one_and_update(
            {"_id": object_id, "status": "active"},
            {"$set": updates},
            return_document=True,
        )

    def resolve_active_alert(
        self,
        container_id: str,
        alert_type: str,
        message: str | None = None,
    ) -> Mapping[str, Any] | None:
        updates: dict[str, Any] = {
            "status": "resolved",
            "resolved_at": utc_now(),
        }

        if message is not None:
            updates["message"] = message

        return self.collection.find_one_and_update(
            {
                "container_id": container_id,
                "alert_type": alert_type,
                "status": "active",
            },
            {"$set": updates},
            return_document=True,
        )

    def get_active_alert(
        self,
        container_id: str,
        alert_type: str,
    ) -> Mapping[str, Any] | None:
        return self.collection.find_one(
            {
                "container_id": container_id,
                "alert_type": alert_type,
                "status": "active",
            }
        )

    def get_active_alerts(
        self,
        *,
        container_id: str | None = None,
        severity: str | None = None,
        alert_type: str | None = None,
    ) -> list[Mapping[str, Any]]:
        query: dict[str, Any] = {"status": "active"}
        self._add_filters(query, container_id, severity, alert_type)
        return list(
            self.collection.find(query).sort("last_seen", -1)
        )

    def get_alert_history(
        self,
        *,
        container_id: str | None = None,
        severity: str | None = None,
        alert_type: str | None = None,
        status: str | None = None,
    ) -> list[Mapping[str, Any]]:
        query: dict[str, Any] = {}

        if status is not None:
            query["status"] = status

        self._add_filters(query, container_id, severity, alert_type)
        return list(
            self.collection.find(query).sort("last_seen", -1)
        )

    def get_alert_by_id(
        self,
        alert_id: str,
    ) -> Mapping[str, Any] | None:
        object_id = self._to_object_id(alert_id)
        return self.collection.find_one({"_id": object_id})

    @staticmethod
    def _add_filters(
        query: dict[str, Any],
        container_id: str | None,
        severity: str | None,
        alert_type: str | None,
    ) -> None:
        if container_id is not None:
            query["container_id"] = container_id

        if severity is not None:
            query["severity"] = severity

        if alert_type is not None:
            query["alert_type"] = alert_type

    @staticmethod
    def _to_object_id(alert_id: Any) -> ObjectId:
        if isinstance(alert_id, ObjectId):
            return alert_id

        try:
            return ObjectId(str(alert_id))
        except (InvalidId, TypeError) as error:
            raise ValueError("Invalid alert ID") from error
