
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class Metric(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "example": {
                "resource_id": "container_1",
                "resource_name": "nginx",
                "cpu_usage": 25.5,
                "memory_usage": 60.2,
                "disk_usage": 45.0,
                "network_rx": 1024,
                "network_tx": 2048,
                "timestamp": "2026-11-30T14:30:00Z"
            }
        }
    )

    resource_id: str
    resource_name: str

    cpu_usage: Optional[float] = Field(default=None, ge=0, le=100)
    memory_usage: Optional[float] = Field(default=None, ge=0, le=100)
    disk_usage: Optional[float] = Field(default=None, ge=0, le=100)

    network_rx: Optional[float] = Field(default=None, ge=0)
    network_tx: Optional[float] = Field(default=None, ge=0)

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
