from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_metric_history_service
from backend.models.metric import MetricHistoryPoint, MetricRanking
from backend.services.metric_history_service import MetricHistoryService


router = APIRouter(
    prefix="/api/metrics",
    tags=["Metric history"],
)

Period = Literal["1h", "24h", "7d"]
MetricName = Literal[
    "cpu_percent",
    "memory_percent",
    "memory_usage_bytes",
    "network_rx_bytes",
    "network_tx_bytes",
]
PERIOD_LENGTHS = {
    "1h": timedelta(hours=1),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
}


@router.get(
    "/history",
    response_model=list[MetricHistoryPoint],
)
def get_metric_history(
    container_id: str = Query(min_length=1),
    period: Period = Query(default="24h"),
    limit: int = Query(default=12000, ge=1, le=12000),
    history_service: MetricHistoryService = Depends(get_metric_history_service),
) -> list[MetricHistoryPoint]:
    end = datetime.now(timezone.utc)
    start = end - PERIOD_LENGTHS[period]
    try:
        documents = history_service.get_history(
            container_id,
            start,
            end,
            limit=limit,
        )
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Metric history query failed: {error}",
        ) from error
    return [MetricHistoryPoint.from_mongo(document) for document in documents]


@router.get(
    "/rankings",
    response_model=list[MetricRanking],
)
def get_metric_rankings(
    metric: MetricName = Query(default="cpu_percent"),
    period: Period = Query(default="24h"),
    history_service: MetricHistoryService = Depends(get_metric_history_service),
) -> list[MetricRanking]:
    end = datetime.now(timezone.utc)
    start = end - PERIOD_LENGTHS[period]
    try:
        rankings = history_service.get_rankings(metric, start, end)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"Metric ranking query failed: {error}",
        ) from error
    return [MetricRanking(**ranking) for ranking in rankings]
