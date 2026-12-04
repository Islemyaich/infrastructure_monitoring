from fastapi import HTTPException, Request

from backend.database.connection import check_mongodb


def get_docker_manager(request: Request):
    manager = getattr(request.app.state, "docker_manager", None)
    if manager is None:
        detail = getattr(request.app.state, "docker_error", None)
        raise HTTPException(
            status_code=503,
            detail=f"Docker is unavailable: {detail or 'not initialized'}",
        )

    try:
        manager.client.ping()
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Docker is unavailable: {error}",
        ) from error
    return manager


def get_monitoring_service(request: Request):
    service = getattr(request.app.state, "monitoring_service", None)
    if service is None:
        detail = getattr(request.app.state, "docker_error", None)
        raise HTTPException(
            status_code=503,
            detail=f"Monitoring is unavailable: {detail or 'not initialized'}",
        )
    return service


def get_alert_service(request: Request):
    service = getattr(request.app.state, "alert_service", None)
    client = getattr(request.app.state, "mongo_client", None)
    if (
        service is None
        or client is None
        or not getattr(request.app.state, "mongodb_ready", False)
    ):
        detail = getattr(request.app.state, "mongodb_error", None)
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB is not ready: {detail or 'initialization is pending'}",
        )

    try:
        check_mongodb(client)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB is unavailable: {error}",
        ) from error
    return service


def get_metric_history_service(request: Request):
    service = getattr(request.app.state, "metric_history_service", None)
    client = getattr(request.app.state, "mongo_client", None)
    if (
        service is None
        or client is None
        or not getattr(request.app.state, "mongodb_ready", False)
    ):
        detail = getattr(request.app.state, "mongodb_error", None)
        raise HTTPException(
            status_code=503,
            detail=f"Metric history is not ready: {detail or 'initialization is pending'}",
        )

    try:
        check_mongodb(client)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB is unavailable: {error}",
        ) from error
    return service
