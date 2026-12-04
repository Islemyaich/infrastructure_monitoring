from datetime import datetime, timezone
from typing import Any, Mapping

from pydantic import BaseModel


class MetricHistoryPoint(BaseModel):
    container_id: str
    container_name: str
    captured_at: datetime
    status: str
    cpu_percent: float | None = None
    memory_usage_bytes: int | None = None
    memory_limit_bytes: int | None = None
    memory_percent: float | None = None
    network_rx_bytes: int | None = None
    network_tx_bytes: int | None = None

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "MetricHistoryPoint":
        container = document["container"]
        captured_at = document["captured_at"]
        # PyMongo defaults to decoding MongoDB UTC dates as naive datetimes.
        # Mark them as UTC before FastAPI serializes them for browser clients.
        if captured_at.tzinfo is None:
            captured_at = captured_at.replace(tzinfo=timezone.utc)
        return cls(
            container_id=container["id"],
            container_name=container["name"],
            captured_at=captured_at,
            status=document["status"],
            cpu_percent=document.get("cpu_percent"),
            memory_usage_bytes=document.get("memory_usage_bytes"),
            memory_limit_bytes=document.get("memory_limit_bytes"),
            memory_percent=document.get("memory_percent"),
            network_rx_bytes=document.get("network_rx_bytes"),
            network_tx_bytes=document.get("network_tx_bytes"),
        )


class MetricRanking(BaseModel):
    container_id: str
    container_name: str
    metric: str
    average: float | None = None
    peak: float | None = None
    total_bytes: int | None = None
    samples: int
