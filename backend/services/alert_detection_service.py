import time
from dataclasses import dataclass
from typing import Callable, Iterable, Mapping, Any

from backend.config.alert_config import AlertConfig
from backend.services.alert_service import AlertService


@dataclass
class PendingMetricState:
    warning_started: float | None = None
    critical_started: float | None = None


class AlertDetectionService:
    def __init__(
        self,
        alert_service: AlertService,
        config: AlertConfig | None = None,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self.alert_service = alert_service
        self.config = config or AlertConfig.from_environment()
        self.monotonic = monotonic
        self._pending: dict[tuple[str, str], PendingMetricState] = {}

    def process_metrics(
        self,
        metrics: Iterable[Mapping[str, Any]],
    ) -> None:
        for metrics_document in metrics:
            self.process_metric(metrics_document)

    def process_metric(
        self,
        metrics: Mapping[str, Any],
    ) -> None:
        container_name = str(metrics.get("container_name", "unknown"))
        container_id = str(
            metrics.get("container_id")
            or container_name
        )

        status = metrics.get("status")

        if status is not None:
            normalized_status = str(status).lower()

            if normalized_status != "running":
                if normalized_status in {
                    "exited",
                    "dead",
                    "created",
                    "paused",
                    "removing",
                    "restarting",
                    "stopped",
                }:
                    self._process_stopped_container(
                        container_id,
                        container_name,
                        normalized_status,
                    )
            else:
                self._resolve_stopped_container(
                    container_id
                )

        if status is not None and str(status).lower() != "running":
            self._reset_metric(container_id, "cpu_percent")
            self._reset_metric(container_id, "memory_percent")
            return

        if status is not None and str(status).lower() == "running":
            cpu_value = self._optional_number(
                metrics.get("cpu_percent")
            )
            memory_value = self._optional_number(
                metrics.get("memory_percent")
            )

            self._evaluate_metric(
                container_id=container_id,
                container_name=container_name,
                metric="cpu_percent",
                alert_type="HIGH_CPU",
                value=cpu_value,
                warning_threshold=self.config.cpu_warning_threshold,
                warning_duration=self.config.cpu_warning_duration,
                critical_threshold=self.config.cpu_critical_threshold,
                critical_duration=self.config.cpu_critical_duration,
            )

            self._evaluate_metric(
                container_id=container_id,
                container_name=container_name,
                metric="memory_percent",
                alert_type="HIGH_MEMORY",
                value=memory_value,
                warning_threshold=self.config.memory_warning_threshold,
                warning_duration=self.config.memory_warning_duration,
                critical_threshold=self.config.memory_critical_threshold,
                critical_duration=self.config.memory_critical_duration,
            )

    def _evaluate_metric(
        self,
        *,
        container_id: str,
        container_name: str,
        metric: str,
        alert_type: str,
        value: float | None,
        warning_threshold: float,
        warning_duration: float,
        critical_threshold: float,
        critical_duration: float,
    ) -> None:
        if value is None:
            return

        key = (container_id, metric)
        state = self._pending.setdefault(
            key,
            PendingMetricState(),
        )
        now = self.monotonic()

        if value < warning_threshold:
            state.warning_started = None
            state.critical_started = None
            self.alert_service.resolve_active_alert(
                container_id,
                alert_type,
                message=(
                    f"{metric} returned below "
                    f"{warning_threshold:g}%"
                ),
            )
            return

        if state.warning_started is None:
            state.warning_started = now

        if value >= critical_threshold:
            if state.critical_started is None:
                state.critical_started = now
        else:
            state.critical_started = None

        severity: str | None = None
        threshold: float | None = None

        if (
            state.critical_started is not None
            and now - state.critical_started >= critical_duration
        ):
            severity = "critical"
            threshold = critical_threshold
        elif (
            state.warning_started is not None
            and now - state.warning_started >= warning_duration
        ):
            severity = "warning"
            threshold = warning_threshold

        if severity is None or threshold is None:
            # Keep the current alert severity until the next severity tier has
            # satisfied its full duration. Leaving critical range alone does
            # not immediately downgrade an active critical alert.
            return

        display_name = metric.replace("_percent", "").upper()
        message = (
            f"{container_name} {display_name} is "
            f"{value:g}% ({severity}, threshold "
            f"{threshold:g}%)"
        )

        existing = self.alert_service.get_active_alert(
            container_id,
            alert_type,
        )

        if existing is None:
            self.alert_service.create_alert(
                container_id=container_id,
                container_name=container_name,
                alert_type=alert_type,
                severity=severity,
                metric=metric,
                current_value=value,
                threshold=threshold,
                message=message,
            )
            return

        self.alert_service.update_alert(
            existing["_id"],
            severity=severity,
            current_value=value,
            threshold=threshold,
            message=message,
            container_name=container_name,
        )

    def _process_stopped_container(
        self,
        container_id: str,
        container_name: str,
        status: str,
    ) -> None:
        existing = self.alert_service.get_active_alert(
            container_id,
            "CONTAINER_STOPPED",
        )
        message = (
            f"{container_name} container is {status}"
        )

        if existing is None:
            self.alert_service.create_alert(
                container_id=container_id,
                container_name=container_name,
                alert_type="CONTAINER_STOPPED",
                severity="critical",
                metric="status",
                current_value=0.0,
                threshold=0.0,
                message=message,
            )
            return

        self.alert_service.update_alert(
            existing["_id"],
            severity="critical",
            current_value=0.0,
            threshold=0.0,
            message=message,
            container_name=container_name,
        )

    def _resolve_stopped_container(
        self,
        container_id: str,
    ) -> None:
        self.alert_service.resolve_active_alert(
            container_id,
            "CONTAINER_STOPPED",
            message="Container returned to running",
        )

    def _reset_metric(
        self,
        container_id: str,
        metric: str,
    ) -> None:
        state = self._pending.get(
            (container_id, metric)
        )

        if state is not None:
            state.warning_started = None
            state.critical_started = None

    @staticmethod
    def _optional_number(value: Any) -> float | None:
        if value is None:
            return None

        try:
            number = float(value)
        except (TypeError, ValueError):
            return None

        if number < 0:
            return None

        return number
