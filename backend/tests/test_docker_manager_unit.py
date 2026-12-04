from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from docker.errors import DockerException, NotFound

from backend.services.docker_manager import DockerManager


def make_manager(monkeypatch, client):
    from_env = Mock(return_value=client)
    monkeypatch.setattr("backend.services.docker_manager.docker.from_env", from_env)
    client.ping.return_value = True
    return DockerManager(), from_env


def test_initialization_pings_engine_and_close_releases_client(monkeypatch):
    client = Mock()
    manager, from_env = make_manager(monkeypatch, client)

    from_env.assert_called_once_with()
    client.ping.assert_called_once_with()
    manager.close()
    client.close.assert_called_once_with()


def test_failed_engine_ping_closes_client_and_raises(monkeypatch):
    client = Mock()
    client.ping.side_effect = DockerException("Docker is unavailable")
    from_env = Mock(return_value=client)
    monkeypatch.setattr("backend.services.docker_manager.docker.from_env", from_env)

    with pytest.raises(RuntimeError, match="Could not connect to Docker"):
        DockerManager()

    client.close.assert_called_once_with()


def test_list_containers_returns_existing_container_information(monkeypatch):
    client = Mock()
    container = SimpleNamespace(
        short_id="abc123",
        name="web",
        status="running",
        image=SimpleNamespace(tags=["nginx:alpine"]),
    )
    client.containers.list.return_value = [container]
    manager, _ = make_manager(monkeypatch, client)

    assert manager.list_containers() == [
        {
            "id": "abc123",
            "name": "web",
            "status": "running",
            "image": ["nginx:alpine"],
        }
    ]
    client.containers.list.assert_called_once_with(all=True)


def test_get_container_returns_details(monkeypatch):
    client = Mock()
    container = SimpleNamespace(
        short_id="abc123",
        name="web",
        status="running",
        image=SimpleNamespace(tags=["nginx:alpine"]),
    )
    client.containers.get.return_value = container
    manager, _ = make_manager(monkeypatch, client)

    assert manager.get_container("web") == {
        "id": "abc123",
        "name": "web",
        "status": "running",
        "image": ["nginx:alpine"],
    }
    client.containers.get.assert_called_once_with("web")


def test_get_container_logs_returns_exit_state_and_recent_output(monkeypatch):
    client = Mock()
    container = Mock()
    container.short_id = "abc123"
    container.name = "web"
    container.status = "exited"
    container.attrs = {
        "State": {
            "Status": "exited",
            "ExitCode": 137,
            "Error": "",
            "OOMKilled": True,
            "FinishedAt": "2026-12-04T12:00:00Z",
        }
    }
    container.logs.return_value = b"2026-12-04T12:00:00Z process killed\n"
    client.containers.get.return_value = container
    manager, _ = make_manager(monkeypatch, client)

    result = manager.get_container_logs("web", tail=50)

    container.reload.assert_called_once_with()
    container.logs.assert_called_once_with(
        stdout=True,
        stderr=True,
        timestamps=True,
        tail=50,
    )
    assert result["exit_code"] == 137
    assert result["oom_killed"] is True
    assert "process killed" in result["logs"]


def test_missing_container_returns_none_and_action_messages(monkeypatch):
    client = Mock()
    client.containers.get.side_effect = NotFound("container not found")
    manager, _ = make_manager(monkeypatch, client)

    assert manager.get_container("missing") is None
    assert manager.start_container("missing") == "Container missing not found"
    assert manager.stop_container("missing") == "Container missing not found"
    assert manager.restart_container("missing") == "Container missing not found"


def test_container_management_actions_call_docker_sdk(monkeypatch):
    client = Mock()
    container = Mock()
    client.containers.get.return_value = container
    manager, _ = make_manager(monkeypatch, client)

    assert manager.start_container("web") == "web started successfully"
    assert manager.stop_container("web") == "web stopped successfully"
    assert manager.restart_container("web") == "web restarted successfully"
    container.start.assert_called_once_with()
    container.stop.assert_called_once_with()
    container.restart.assert_called_once_with()
