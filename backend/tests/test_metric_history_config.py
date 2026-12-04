import pytest

from backend.config.metric_history_config import MetricHistoryConfig


def test_metric_history_config_uses_documented_defaults(monkeypatch):
    monkeypatch.delenv("METRIC_HISTORY_INTERVAL_SECONDS", raising=False)
    monkeypatch.delenv("METRIC_HISTORY_RETENTION_DAYS", raising=False)

    config = MetricHistoryConfig.from_environment()

    assert config.interval_seconds == 60
    assert config.retention_days == 30
    assert config.retention_seconds == 30 * 24 * 60 * 60


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("METRIC_HISTORY_INTERVAL_SECONDS", "0"),
        ("METRIC_HISTORY_INTERVAL_SECONDS", "not-a-number"),
        ("METRIC_HISTORY_RETENTION_DAYS", "-1"),
    ],
)
def test_metric_history_config_rejects_invalid_values(monkeypatch, name, value):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError, match=name):
        MetricHistoryConfig.from_environment()
