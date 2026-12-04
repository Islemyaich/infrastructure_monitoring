import os
from dataclasses import dataclass


@dataclass(frozen=True)
class MetricHistoryConfig:
    interval_seconds: int = 60
    retention_days: int = 30

    @property
    def retention_seconds(self) -> int:
        return self.retention_days * 24 * 60 * 60

    @classmethod
    def from_environment(cls) -> "MetricHistoryConfig":
        config = cls(
            interval_seconds=_env_positive_int(
                "METRIC_HISTORY_INTERVAL_SECONDS", 60
            ),
            retention_days=_env_positive_int(
                "METRIC_HISTORY_RETENTION_DAYS", 30
            ),
        )
        config.validate()
        return config

    def validate(self) -> None:
        if self.interval_seconds <= 0:
            raise ValueError("METRIC_HISTORY_INTERVAL_SECONDS must be positive")
        if self.retention_days <= 0:
            raise ValueError("METRIC_HISTORY_RETENTION_DAYS must be positive")


def _env_positive_int(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be a positive integer") from error
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value
