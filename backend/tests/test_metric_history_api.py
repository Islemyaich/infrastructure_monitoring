from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.dependencies import get_metric_history_service
from backend.routes.metric_history import router


class FakeHistoryService:
    def __init__(self):
        self.history_args = None
        self.ranking_args = None

    def get_history(self, container_id, start, end, *, limit):
        self.history_args = (container_id, start, end, limit)
        return [
            {
                "container": {"id": container_id, "name": "web"},
                "captured_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
                "status": "running",
                "cpu_percent": 42.5,
                "memory_usage_bytes": 1024,
                "memory_limit_bytes": 4096,
                "memory_percent": 25.0,
                "network_rx_bytes": 200,
                "network_tx_bytes": 300,
            }
        ]

    def get_rankings(self, metric, start, end):
        self.ranking_args = (metric, start, end)
        return [
            {
                "container_id": "full-id",
                "container_name": "web",
                "metric": metric,
                "average": 42.5,
                "peak": 85.0,
                "total_bytes": None,
                "samples": 2,
            }
        ]


def make_client():
    app = FastAPI()
    service = FakeHistoryService()
    app.include_router(router)
    app.dependency_overrides[get_metric_history_service] = lambda: service
    return TestClient(app), service


def test_history_endpoint_returns_real_metric_fields():
    client, service = make_client()

    response = client.get(
        "/api/metrics/history",
        params={"container_id": "full-id", "period": "1h"},
    )

    assert response.status_code == 200
    assert response.json()[0]["container_id"] == "full-id"
    assert response.json()[0]["memory_usage_bytes"] == 1024
    assert service.history_args[0] == "full-id"
    assert service.history_args[3] == 12000


def test_history_endpoint_marks_mongodb_naive_datetimes_as_utc():
    client, service = make_client()
    service.get_history = lambda container_id, start, end, *, limit: [
        {
            "container": {"id": container_id, "name": "web"},
            "captured_at": datetime(2026, 1, 1),
            "status": "running",
        }
    ]

    response = client.get(
        "/api/metrics/history",
        params={"container_id": "full-id", "period": "1h"},
    )

    assert response.status_code == 200
    # Pydantic serializes UTC as the equivalent ISO-8601 `Z` suffix.
    assert response.json()[0]["captured_at"].endswith("Z")


def test_rankings_endpoint_accepts_metric_and_period():
    client, service = make_client()

    response = client.get(
        "/api/metrics/rankings",
        params={"metric": "memory_percent", "period": "7d"},
    )

    assert response.status_code == 200
    assert response.json()[0]["metric"] == "memory_percent"
    assert response.json()[0]["average"] == 42.5
    assert service.ranking_args[0] == "memory_percent"


def test_history_endpoint_validates_container_id_and_period():
    client, _ = make_client()

    assert client.get("/api/metrics/history", params={"period": "24h"}).status_code == 422
    assert client.get(
        "/api/metrics/history",
        params={"container_id": "full-id", "period": "30d"},
    ).status_code == 422
