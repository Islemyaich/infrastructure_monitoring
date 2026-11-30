
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Event(BaseModel):
    event_type: str
    resource_id: str
    resource_name: str

    description: str

    severity: Literal["info", "warning", "critical"] = "info"

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    details: Optional[dict] = None
