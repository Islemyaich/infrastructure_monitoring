
import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from backend.config.alert_config import AlertConfig
from backend.config.metric_history_config import MetricHistoryConfig
from backend.database.connection import (
    check_mongodb,
    create_mongo_client,
    get_alerts_collection,
    get_database,
    get_metric_history_collection_name,
)
from backend.database.indexes import (
    create_alert_indexes,
    ensure_metric_history_collection,
)
from backend.routes.containers import router as containers_router
from backend.routes.metrics import router as metrics_router
from backend.routes.alerts import router as alerts_router
from backend.routes.metric_history import router as metric_history_router
from backend.services.alert_detection_service import AlertDetectionService
from backend.services.alert_service import AlertService
from backend.services.docker_manager import DockerManager
from backend.services.metric_history_service import MetricHistoryService
from backend.services.monitoring import MonitoringService


logger = logging.getLogger(__name__)


async def run_blocking(function, *args):
    """Run a synchronous client call and drain it before honoring cancellation."""
    worker = asyncio.create_task(asyncio.to_thread(function, *args))
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        try:
            await worker
        except Exception:
            pass
        raise


async def monitoring_loop(
    monitoring_service: MonitoringService,
    detection_service: AlertDetectionService,
    interval: float,
    metric_history_service: MetricHistoryService | None = None,
    history_interval: float = 60.0,
) -> None:
    last_history_write: float | None = None
    while True:
        try:
            metrics = await run_blocking(
                monitoring_service.get_all_metrics
            )
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.exception(
                "Monitoring cycle failed: %s",
                error,
            )
            await asyncio.sleep(interval)
            continue

        try:
            await run_blocking(
                detection_service.process_metrics,
                metrics,
            )
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.exception("Alert detection cycle failed: %s", error)

        now = time.monotonic()
        if (
            metric_history_service is not None
            and (
                last_history_write is None
                or now - last_history_write >= history_interval
            )
        ):
            try:
                await run_blocking(
                    metric_history_service.store_snapshots,
                    metrics,
                )
            except asyncio.CancelledError:
                raise
            except Exception as error:
                logger.exception("Could not persist metric history: %s", error)
            else:
                last_history_write = now

        await asyncio.sleep(interval)


async def dependency_recovery_loop(
    app: FastAPI,
    alert_config: AlertConfig,
    metric_history_config: MetricHistoryConfig,
) -> None:
    """Retry dependency initialization and start monitoring exactly once."""
    interval = alert_config.monitoring_interval

    while True:
        try:
            manager = app.state.docker_manager
            if manager is None:
                manager = await run_blocking(DockerManager)
                app.state.docker_manager = manager
                app.state.monitoring_service = MonitoringService(manager)
            else:
                await run_blocking(manager.client.ping)
                if app.state.monitoring_service is None:
                    app.state.monitoring_service = MonitoringService(manager)
            app.state.docker_ready = True
            app.state.docker_error = None
        except asyncio.CancelledError:
            raise
        except Exception as error:
            app.state.docker_ready = False
            app.state.docker_error = str(error)
            logger.warning(
                "Docker initialization or health check failed; retrying: %s",
                error,
            )

        try:
            client = app.state.mongo_client
            if client is None:
                client = await run_blocking(create_mongo_client)
                app.state.mongo_client = client

            database = get_database(client)
            collection = get_alerts_collection(client)
            if app.state.alert_service is None:
                app.state.alert_service = AlertService(collection)

            await run_blocking(check_mongodb, client)
            if not app.state.mongodb_ready:
                await run_blocking(create_alert_indexes, collection)
                history_collection = await run_blocking(
                    ensure_metric_history_collection,
                    database,
                    get_metric_history_collection_name(),
                    metric_history_config.retention_seconds,
                )
                app.state.metric_history_collection = history_collection
                if app.state.metric_history_service is None:
                    app.state.metric_history_service = MetricHistoryService(
                        history_collection
                    )
            app.state.mongodb_ready = True
            app.state.mongodb_error = None
        except asyncio.CancelledError:
            raise
        except Exception as error:
            app.state.mongodb_ready = False
            app.state.mongodb_error = str(error)
            logger.warning(
                "MongoDB initialization or health check failed; retrying: %s",
                error,
            )

        if (
            app.state.docker_ready
            and app.state.mongodb_ready
            and app.state.metric_history_service is not None
            and (
                app.state.monitoring_task is None
                or app.state.monitoring_task.done()
            )
        ):
            detection_service = AlertDetectionService(
                app.state.alert_service,
                config=alert_config,
            )
            app.state.monitoring_task = asyncio.create_task(
                monitoring_loop(
                    app.state.monitoring_service,
                    detection_service,
                    interval,
                    app.state.metric_history_service,
                    metric_history_config.interval_seconds,
                ),
                name="infrapulse-monitoring",
            )
            logger.info("Monitoring loop started")

        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    alert_config = AlertConfig.from_environment()
    metric_history_config = MetricHistoryConfig.from_environment()
    app.state.docker_manager = None
    app.state.monitoring_service = None
    app.state.alert_service = None
    app.state.metric_history_collection = None
    app.state.metric_history_service = None
    app.state.mongo_client = None
    app.state.docker_error = None
    app.state.docker_ready = False
    app.state.mongodb_error = None
    app.state.mongodb_ready = False
    app.state.monitoring_task = None
    recovery_task = asyncio.create_task(
        dependency_recovery_loop(
            app,
            alert_config,
            metric_history_config,
        ),
        name="infrapulse-dependency-recovery",
    )

    try:
        yield
    finally:
        recovery_task.cancel()
        try:
            await recovery_task
        except asyncio.CancelledError:
            pass

        monitoring_task = app.state.monitoring_task
        if monitoring_task is not None:
            monitoring_task.cancel()
            try:
                await monitoring_task
            except asyncio.CancelledError:
                pass

        docker_manager = app.state.docker_manager
        if docker_manager is not None:
            try:
                docker_manager.close()
            except Exception:
                logger.exception("Could not close Docker client")

        mongo_client = app.state.mongo_client
        if mongo_client is not None:
            try:
                mongo_client.close()
            except Exception:
                logger.exception("Could not close MongoDB client")


app = FastAPI(
    title="InfraPulse API",
    description="Infrastructure and container management platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(containers_router)
app.include_router(metrics_router)
app.include_router(alerts_router)
app.include_router(metric_history_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to InfraPulse API",
        "status": "running"
    }


@app.get("/health")
def health():
    docker_status = "unavailable"
    mongodb_status = "initializing"
    details = {}

    docker_manager = getattr(app.state, "docker_manager", None)
    if docker_manager is not None:
        try:
            docker_manager.client.ping()
            docker_status = "healthy"
        except Exception as error:
            details["docker"] = str(error)
    else:
        details["docker"] = getattr(app.state, "docker_error", None)

    mongo_client = getattr(app.state, "mongo_client", None)
    if mongo_client is not None:
        try:
            check_mongodb(mongo_client)
            if app.state.mongodb_ready:
                mongodb_status = "healthy"
            else:
                details["mongodb"] = (
                    getattr(app.state, "mongodb_error", None)
                    or "MongoDB indexes are not initialized"
                )
        except Exception as error:
            mongodb_status = "unavailable"
            details["mongodb"] = str(error)
    else:
        mongodb_status = "unavailable"
        details["mongodb"] = getattr(app.state, "mongodb_error", None)

    status = (
        "healthy"
        if docker_status == "healthy" and mongodb_status == "healthy"
        else "degraded"
    )
    response = {
        "status": status,
        "dependencies": {"docker": docker_status, "mongodb": mongodb_status},
    }
    if details:
        response["details"] = details
    if status != "healthy":
        raise HTTPException(status_code=503, detail=response)
    return response
