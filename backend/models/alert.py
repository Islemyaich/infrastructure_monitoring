from datetime import datetime
from typing import Literal, Mapping, Any

from pydantic import BaseModel, ConfigDict


AlertSeverity = Literal["warning", "critical"]
AlertStatus = Literal["active", "resolved"]


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    container_id: str
    container_name: str
    alert_type: str
    severity: AlertSeverity
    metric: str
    current_value: float
    threshold: float
    status: AlertStatus
    message: str
    first_seen: datetime
    last_seen: datetime
    resolved_at: datetime | None = None

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "AlertResponse":
        return cls(
            id=str(document["_id"]),
            container_id=document["container_id"],
            container_name=document["container_name"],
            alert_type=document["alert_type"],
            severity=document["severity"],
            metric=document["metric"],
            current_value=document["current_value"],
            threshold=document["threshold"],
            status=document["status"],
            message=document["message"],
            first_seen=document["first_seen"],
            last_seen=document["last_seen"],
            resolved_at=document.get("resolved_at"),
        )
