import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AlertConfig:
    cpu_warning_threshold: float = 80.0
    cpu_warning_duration: float = 30.0
    cpu_critical_threshold: float = 95.0
    cpu_critical_duration: float = 5.0
    memory_warning_threshold: float = 85.0
    memory_warning_duration: float = 30.0
    memory_critical_threshold: float = 95.0
    memory_critical_duration: float = 5.0
    monitoring_interval: float = 10.0

    @classmethod
    def from_environment(cls) -> "AlertConfig":
        config = cls(
            cpu_warning_threshold=_env_float(
                "CPU_WARNING_THRESHOLD", 80.0
            ),
            cpu_warning_duration=_env_float(
                "CPU_WARNING_DURATION", 30.0
            ),
            cpu_critical_threshold=_env_float(
                "CPU_CRITICAL_THRESHOLD", 95.0
            ),
            cpu_critical_duration=_env_float(
                "CPU_CRITICAL_DURATION", 5.0
            ),
            memory_warning_threshold=_env_float(
                "MEMORY_WARNING_THRESHOLD", 85.0
            ),
            memory_warning_duration=_env_float(
                "MEMORY_WARNING_DURATION", 30.0
            ),
            memory_critical_threshold=_env_float(
                "MEMORY_CRITICAL_THRESHOLD", 95.0
            ),
            memory_critical_duration=_env_float(
                "MEMORY_CRITICAL_DURATION", 5.0
            ),
            monitoring_interval=_env_float(
                "MONITORING_INTERVAL", 10.0
            ),
        )
        config.validate()
        return config

    def validate(self) -> None:
        if not 0.0 <= self.cpu_warning_threshold <= 100.0:
            raise ValueError("CPU_WARNING_THRESHOLD must be between 0 and 100")

        if not 0.0 <= self.cpu_critical_threshold <= 100.0:
            raise ValueError("CPU_CRITICAL_THRESHOLD must be between 0 and 100")

        if self.cpu_critical_threshold <= self.cpu_warning_threshold:
            raise ValueError(
                "CPU_CRITICAL_THRESHOLD must be higher than "
                "CPU_WARNING_THRESHOLD"
            )

        if not 0.0 <= self.memory_warning_threshold <= 100.0:
            raise ValueError(
                "MEMORY_WARNING_THRESHOLD must be between 0 and 100"
            )

        if not 0.0 <= self.memory_critical_threshold <= 100.0:
            raise ValueError(
                "MEMORY_CRITICAL_THRESHOLD must be between 0 and 100"
            )

        if self.memory_critical_threshold <= self.memory_warning_threshold:
            raise ValueError(
                "MEMORY_CRITICAL_THRESHOLD must be higher than "
                "MEMORY_WARNING_THRESHOLD"
            )

        durations = (
            self.cpu_warning_duration,
            self.cpu_critical_duration,
            self.memory_warning_duration,
            self.memory_critical_duration,
            self.monitoring_interval,
        )

        if any(duration < 0 for duration in durations):
            raise ValueError("Alert durations and monitoring interval cannot be negative")

        if self.monitoring_interval == 0:
            raise ValueError("MONITORING_INTERVAL must be greater than zero")


def _env_float(name: str, default: float) -> float:
    raw_value = os.getenv(name)

    if raw_value is None:
        return default

    try:
        return float(raw_value)
    except ValueError as error:
        raise ValueError(
            f"{name} must contain a valid number, received {raw_value!r}"
        ) from error
