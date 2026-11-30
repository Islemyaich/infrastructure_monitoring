
from fastapi import APIRouter, Query

from backend.schemas.metric import Metric
from backend.repositories.metrics_repository import (
    insert_metric,
    get_metrics_by_resource,
    get_latest_metrics
)

router = APIRouter(
    prefix="/api/metrics",
    tags=["Metrics"]
)


@router.get("/")
def read_latest_metrics(limit: int = Query(default=20, ge=1, le=500)):
    """Get the latest metrics from all resources."""

    return get_latest_metrics(limit)


@router.get("/{resource_id}")
def read_resource_metrics(
    resource_id: str,
    limit: int = Query(default=100, ge=1, le=1000)
):
    """Get metric history for a specific resource."""

    return get_metrics_by_resource(resource_id, limit)


@router.post("/", status_code=201)
def create_metric(metric: Metric):
    """Save a new metric."""

    metric_id = insert_metric(metric)

    return {
        "message": "Metric saved successfully",
        "id": metric_id
    }
