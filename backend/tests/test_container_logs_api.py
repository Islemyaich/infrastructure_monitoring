from unittest.mock import Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.dependencies import get_docker_manager
from backend.routes.containers import router


def make_client():
    app = FastAPI()
    manager = Mock()
    manager.client.ping.return_value = True
    manager.get_container_logs.return_value = {
        "id": "abc123",
        "name": "web",
        "status": "exited",
        "exit_code": 137,
        "error": None,
        "oom_killed": True,
        "finished_at": "2026-12-04T12:00:00Z",
        "logs": "process killed",
    }
    app.include_router(router)
    app.dependency_overrides[get_docker_manager] = lambda: manager
    return TestClient(app), manager


def test_container_logs_endpoint_returns_logs_and_exit_reason_fields():
    client, manager = make_client()

    response = client.get("/containers/web/logs?tail=50")

    assert response.status_code == 200
    assert response.json()["exit_code"] == 137
    assert response.json()["oom_killed"] is True
    assert response.json()["logs"] == "process killed"
    manager.get_container_logs.assert_called_once_with("web", tail=50)


def test_container_logs_endpoint_limits_tail_size():
    client, _ = make_client()

    response = client.get("/containers/web/logs?tail=501")

    assert response.status_code == 422
