import asyncio
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI, HTTPException

from backend import main
from backend.config.alert_config import AlertConfig


class FakeMongoClient:
    def __init__(self):
        self.close_count = 0

    def close(self):
        self.close_count += 1


class FakeDockerManager:
    def __init__(self):
        self.client = Mock()
        self.close_count = 0

    def close(self):
        self.close_count += 1


def configure_lifespan(monkeypatch, *, interval=0.01):
    config = AlertConfig(monitoring_interval=interval)
    monkeypatch.setattr(
        main.AlertConfig,
        "from_environment",
        classmethod(lambda cls: config),
    )
    return FastAPI(lifespan=main.lifespan)


async def never_ending_monitor(started, stopped, calls, *args):
    calls.append(args)
    started.set()
    try:
        await asyncio.Future()
    finally:
        stopped.set()


@pytest.mark.asyncio
async def test_lifespan_starts_shared_services_once_and_cleans_them_up(monkeypatch):
    app = configure_lifespan(monkeypatch)
    mongo_client = FakeMongoClient()
    docker_manager = FakeDockerManager()
    collection = object()
    database = object()
    history_collection = object()
    monitor_started = asyncio.Event()
    monitor_stopped = asyncio.Event()
    monitor_calls = []
    factory_calls = {"mongo": 0, "docker": 0, "indexes": 0, "history": 0}

    def make_mongo_client():
        factory_calls["mongo"] += 1
        return mongo_client

    def make_docker_manager():
        factory_calls["docker"] += 1
        return docker_manager

    def create_indexes(actual_collection):
        assert actual_collection is collection
        factory_calls["indexes"] += 1

    def ensure_history(actual_database, name, retention_seconds):
        assert actual_database is database
        assert name == "metric_history"
        assert retention_seconds == 30 * 24 * 60 * 60
        factory_calls["history"] += 1
        return history_collection

    async def monitor(*args):
        await never_ending_monitor(
            monitor_started,
            monitor_stopped,
            monitor_calls,
            *args,
        )

    monkeypatch.setattr(main, "create_mongo_client", make_mongo_client)
    monkeypatch.setattr(main, "get_alerts_collection", lambda client: collection)
    monkeypatch.setattr(main, "get_database", lambda client: database)
    monkeypatch.setattr(main, "get_metric_history_collection_name", lambda: "metric_history")
    monkeypatch.setattr(main, "check_mongodb", lambda client: None)
    monkeypatch.setattr(main, "create_alert_indexes", create_indexes)
    monkeypatch.setattr(main, "ensure_metric_history_collection", ensure_history)
    monkeypatch.setattr(main, "DockerManager", make_docker_manager)
    monkeypatch.setattr(main, "MonitoringService", lambda manager: object())
    monkeypatch.setattr(main, "AlertService", lambda actual_collection: object())
    monkeypatch.setattr(main, "MetricHistoryService", lambda actual_collection: object())
    monkeypatch.setattr(main, "AlertDetectionService", lambda *args, **kwargs: object())
    monkeypatch.setattr(main, "monitoring_loop", monitor)

    async with app.router.lifespan_context(app):
        await asyncio.wait_for(monitor_started.wait(), timeout=1)
        assert app.state.docker_manager is docker_manager
        assert app.state.mongo_client is mongo_client
        assert app.state.mongodb_ready is True
        await asyncio.sleep(0.04)

        assert factory_calls == {
            "mongo": 1,
            "docker": 1,
            "indexes": 1,
            "history": 1,
        }
        assert len(monitor_calls) == 1
        recovery_task = next(
            task
            for task in asyncio.all_tasks()
            if task.get_name() == "infrapulse-dependency-recovery"
        )
        monitoring_task = app.state.monitoring_task

    assert recovery_task.done()
    assert monitoring_task.done()
    assert monitor_stopped.is_set()
    assert mongo_client.close_count == 1
    assert docker_manager.close_count == 1


@pytest.mark.asyncio
async def test_startup_retries_docker_ping_and_mongodb_index_creation(monkeypatch):
    app = configure_lifespan(monkeypatch)
    mongo_client = FakeMongoClient()
    docker_manager = FakeDockerManager()
    monitor_started = asyncio.Event()
    monitor_stopped = asyncio.Event()
    monitor_calls = []
    counts = {
        "mongo_factory": 0,
        "docker_factory": 0,
        "ping": 0,
        "indexes": 0,
        "history": 0,
    }

    def make_mongo_client():
        counts["mongo_factory"] += 1
        return mongo_client

    def make_docker_manager():
        counts["docker_factory"] += 1
        if counts["docker_factory"] == 1:
            raise RuntimeError("Docker is starting")
        return docker_manager

    def check_mongodb(client):
        counts["ping"] += 1
        if counts["ping"] == 1:
            raise RuntimeError("MongoDB is starting")

    def create_indexes(collection):
        counts["indexes"] += 1
        if counts["indexes"] == 1:
            raise RuntimeError("Index creation failed")

    def ensure_history(database, name, retention_seconds):
        counts["history"] += 1
        return object()

    async def monitor(*args):
        await never_ending_monitor(
            monitor_started,
            monitor_stopped,
            monitor_calls,
            *args,
        )

    monkeypatch.setattr(main, "create_mongo_client", make_mongo_client)
    monkeypatch.setattr(main, "get_alerts_collection", lambda client: object())
    monkeypatch.setattr(main, "get_database", lambda client: object())
    monkeypatch.setattr(main, "get_metric_history_collection_name", lambda: "metric_history")
    monkeypatch.setattr(main, "check_mongodb", check_mongodb)
    monkeypatch.setattr(main, "create_alert_indexes", create_indexes)
    monkeypatch.setattr(main, "ensure_metric_history_collection", ensure_history)
    monkeypatch.setattr(main, "DockerManager", make_docker_manager)
    monkeypatch.setattr(main, "MonitoringService", lambda manager: object())
    monkeypatch.setattr(main, "AlertService", lambda collection: object())
    monkeypatch.setattr(main, "MetricHistoryService", lambda collection: object())
    monkeypatch.setattr(main, "AlertDetectionService", lambda *args, **kwargs: object())
    monkeypatch.setattr(main, "monitoring_loop", monitor)

    async with app.router.lifespan_context(app):
        await asyncio.wait_for(monitor_started.wait(), timeout=1)
        assert app.state.docker_ready is True
        assert app.state.mongodb_ready is True
        assert counts == {
            "mongo_factory": 1,
            "docker_factory": 2,
            "ping": 3,
            "indexes": 2,
            "history": 1,
        }
        await asyncio.sleep(0.03)
        assert len(monitor_calls) == 1

    assert monitor_stopped.is_set()
    assert mongo_client.close_count == 1
    assert docker_manager.close_count == 1


def test_health_is_not_ready_when_ping_succeeds_but_indexes_failed(monkeypatch):
    app_state = main.app.state
    sentinel = object()
    keys = ("docker_manager", "mongo_client", "mongodb_ready", "mongodb_error")
    previous = {key: getattr(app_state, key, sentinel) for key in keys}

    try:
        docker_manager = FakeDockerManager()
        app_state.docker_manager = docker_manager
        app_state.mongo_client = FakeMongoClient()
        app_state.mongodb_ready = False
        app_state.mongodb_error = "Index creation failed"
        monkeypatch.setattr(main, "check_mongodb", lambda client: None)

        with pytest.raises(HTTPException) as raised:
            main.health()

        assert raised.value.status_code == 503
        assert raised.value.detail["dependencies"]["mongodb"] == "initializing"
        assert raised.value.detail["details"]["mongodb"] == "Index creation failed"
    finally:
        for key, value in previous.items():
            if value is sentinel:
                app_state._state.pop(key, None)
            else:
                setattr(app_state, key, value)


def test_importing_application_does_not_open_external_clients():
    project_root = Path(__file__).resolve().parents[2]
    code = (
        "import docker, pymongo\n"
        "def forbidden(*args, **kwargs):\n"
        "    raise AssertionError('connection attempted during import')\n"
        "docker.from_env = forbidden\n"
        "pymongo.MongoClient.__init__ = forbidden\n"
        "import backend.main\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=project_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
