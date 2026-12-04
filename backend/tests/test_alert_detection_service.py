from backend.config.alert_config import AlertConfig
from backend.services.alert_detection_service import AlertDetectionService


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeAlertService:
    def __init__(self) -> None:
        self.active: dict[tuple[str, str], dict] = {}
        self.created_count = 0

    def get_active_alert(
        self,
        container_id: str,
        alert_type: str,
    ) -> dict | None:
        return self.active.get((container_id, alert_type))

    def create_alert(self, **kwargs) -> dict:
        self.created_count += 1
        alert = dict(kwargs)
        alert["_id"] = str(self.created_count)
        key = (kwargs["container_id"], kwargs["alert_type"])
        self.active[key] = alert
        return alert

    def update_alert(
        self,
        alert_id: str,
        **kwargs,
    ) -> dict | None:
        for key, alert in list(self.active.items()):
            if alert["_id"] == alert_id:
                alert.update(kwargs)
                alert.pop("container_name", None)
                return alert

        return None

    def resolve_active_alert(
        self,
        container_id: str,
        alert_type: str,
        message: str | None = None,
    ) -> dict | None:
        return self.active.pop(
            (container_id, alert_type),
            None,
        )


def make_engine():
    clock = FakeClock()
    alerts = FakeAlertService()
    engine = AlertDetectionService(
        alerts,
        config=AlertConfig(),
        monotonic=clock,
    )
    return engine, alerts, clock


def running_metrics(
    container_id: str = "container-1",
    container_name: str = "server-1",
    cpu: float | None = 20.0,
    memory: float | None = 30.0,
) -> dict:
    return {
        "container_id": container_id,
        "container_name": container_name,
        "status": "running",
        "cpu_percent": cpu,
        "memory_percent": memory,
    }


def test_normal_container_creates_no_alert():
    engine, alerts, _ = make_engine()

    engine.process_metric(running_metrics())

    assert alerts.active == {}


def test_temporary_cpu_spike_does_not_alert():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=90))
    clock.now = 10
    engine.process_metric(running_metrics(cpu=90))

    assert alerts.active == {}


def test_persistent_cpu_warning_alert():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=90))
    clock.now = 30
    engine.process_metric(running_metrics(cpu=90))

    alert = alerts.active[("container-1", "HIGH_CPU")]
    assert alert["severity"] == "warning"
    assert alert["threshold"] == 80


def test_persistent_memory_warning_alert():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(memory=90))
    clock.now = 30
    engine.process_metric(running_metrics(memory=90))

    alert = alerts.active[("container-1", "HIGH_MEMORY")]
    assert alert["severity"] == "warning"
    assert alert["threshold"] == 85


def test_persistent_cpu_critical_alert():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=98))
    clock.now = 5
    engine.process_metric(running_metrics(cpu=98))

    alert = alerts.active[("container-1", "HIGH_CPU")]
    assert alert["severity"] == "critical"
    assert alert["threshold"] == 95


def test_critical_cpu_alert_stays_critical_before_warning_duration():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=98))
    clock.now = 5
    engine.process_metric(running_metrics(cpu=98))

    clock.now = 6
    engine.process_metric(running_metrics(cpu=90))

    alert = alerts.active[("container-1", "HIGH_CPU")]
    assert alert["severity"] == "critical"
    assert alert["threshold"] == 95
    assert alerts.created_count == 1


def test_critical_cpu_alert_downgrades_after_warning_duration():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=98))
    clock.now = 5
    engine.process_metric(running_metrics(cpu=98))
    clock.now = 6
    engine.process_metric(running_metrics(cpu=90))

    clock.now = 29.99
    engine.process_metric(running_metrics(cpu=90))
    alert = alerts.active[("container-1", "HIGH_CPU")]
    assert alert["severity"] == "critical"

    clock.now = 30
    engine.process_metric(running_metrics(cpu=90))

    alert = alerts.active[("container-1", "HIGH_CPU")]
    assert alert["severity"] == "warning"
    assert alert["threshold"] == 80
    assert alerts.created_count == 1


def test_high_memory_creates_critical_alert():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(memory=97))
    clock.now = 5
    engine.process_metric(running_metrics(memory=97))

    alert = alerts.active[("container-1", "HIGH_MEMORY")]
    assert alert["severity"] == "critical"
    assert alert["threshold"] == 95


def test_critical_cpu_alert_resolves_below_warning_threshold():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=98))
    clock.now = 5
    engine.process_metric(running_metrics(cpu=98))

    clock.now = 6
    engine.process_metric(running_metrics(cpu=20))

    assert ("container-1", "HIGH_CPU") not in alerts.active


def test_stopped_container_creates_critical_alert():
    engine, alerts, _ = make_engine()

    engine.process_metric(
        {
            "container_id": "container-1",
            "container_name": "server-1",
            "status": "exited",
            "cpu_percent": None,
            "memory_percent": None,
        }
    )

    alert = alerts.active[
        ("container-1", "CONTAINER_STOPPED")
    ]
    assert alert["severity"] == "critical"


def test_duplicate_high_cpu_keeps_one_alert():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=98))
    clock.now = 5

    for now in (5, 60, 120):
        clock.now = now
        engine.process_metric(running_metrics(cpu=98))

    cpu_alerts = [
        alert
        for (container_id, alert_type), alert in alerts.active.items()
        if container_id == "container-1"
        and alert_type == "HIGH_CPU"
    ]
    assert len(cpu_alerts) == 1
    assert alerts.created_count == 1


def test_warning_escalates_to_critical():
    engine, alerts, clock = make_engine()

    engine.process_metric(running_metrics(cpu=90))
    clock.now = 30
    engine.process_metric(running_metrics(cpu=90))

    engine.process_metric(running_metrics(cpu=98))
    clock.now = 35
    engine.process_metric(running_metrics(cpu=98))

    alert = alerts.active[("container-1", "HIGH_CPU")]
    assert alert["severity"] == "critical"
    assert alerts.created_count == 1


def test_missing_metrics_do_not_resolve_or_alert():
    engine, alerts, _ = make_engine()

    engine.process_metric(running_metrics(cpu=None, memory=None))

    assert alerts.active == {}


def test_multiple_containers_have_independent_state():
    engine, alerts, clock = make_engine()

    engine.process_metric(
        running_metrics(
            container_id="container-1",
            cpu=90,
        )
    )
    engine.process_metric(
        running_metrics(
            container_id="container-2",
            cpu=98,
        )
    )
    clock.now = 30
    engine.process_metric(
        running_metrics(
            container_id="container-1",
            cpu=90,
        )
    )
    engine.process_metric(
        running_metrics(
            container_id="container-2",
            cpu=98,
        )
    )

    assert ("container-1", "HIGH_CPU") in alerts.active
    assert ("container-2", "HIGH_CPU") in alerts.active
