
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Alert(BaseModel):
    title: str
    message: str

    resource_id: str
    resource_name: str

    severity: Literal["warning", "critical"] = "warning"

    status: Literal["active", "acknowledged", "resolved"] = "active"

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    resolved_at: Optional[datetime] = None
