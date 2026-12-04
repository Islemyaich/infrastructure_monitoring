from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_alert_service
from backend.models.alert import AlertResponse
from backend.services.alert_service import AlertService


router = APIRouter(
    prefix="/api/alerts",
    tags=["Alerts"],
)

@router.get(
    "",
    response_model=list[AlertResponse],
)
@router.get(
    "/",
    response_model=list[AlertResponse],
)
def get_alerts(
    container_id: str | None = Query(default=None),
    severity: Literal["warning", "critical"] | None = Query(
        default=None
    ),
    alert_type: str | None = Query(default=None),
    status: Literal["active", "resolved"] | None = Query(
        default=None
    ),
    alert_service: AlertService = Depends(get_alert_service),
) -> list[AlertResponse]:
    try:
        if status == "active":
            documents = alert_service.get_active_alerts(
                container_id=container_id,
                severity=severity,
                alert_type=alert_type,
            )
        elif status == "resolved":
            documents = alert_service.get_alert_history(
                container_id=container_id,
                severity=severity,
                alert_type=alert_type,
                status="resolved",
            )
        else:
            documents = alert_service.get_alert_history(
                container_id=container_id,
                severity=severity,
                alert_type=alert_type,
            )
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB alert query failed: {error}",
        ) from error

    return [
        AlertResponse.from_mongo(document)
        for document in documents
    ]


@router.get(
    "/active",
    response_model=list[AlertResponse],
)
def get_active_alerts(
    container_id: str | None = Query(default=None),
    severity: Literal["warning", "critical"] | None = Query(
        default=None
    ),
    alert_type: str | None = Query(default=None),
    alert_service: AlertService = Depends(get_alert_service),
) -> list[AlertResponse]:
    try:
        documents = alert_service.get_active_alerts(
            container_id=container_id,
            severity=severity,
            alert_type=alert_type,
        )
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB active-alert query failed: {error}",
        ) from error

    return [
        AlertResponse.from_mongo(document)
        for document in documents
    ]


@router.get(
    "/history",
    response_model=list[AlertResponse],
)
def get_alert_history(
    container_id: str | None = Query(default=None),
    severity: Literal["warning", "critical"] | None = Query(
        default=None
    ),
    alert_type: str | None = Query(default=None),
    status: Literal["active", "resolved"] | None = Query(
        default=None
    ),
    alert_service: AlertService = Depends(get_alert_service),
) -> list[AlertResponse]:
    try:
        documents = alert_service.get_alert_history(
            container_id=container_id,
            severity=severity,
            alert_type=alert_type,
            status=status,
        )
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB alert-history query failed: {error}",
        ) from error

    return [
        AlertResponse.from_mongo(document)
        for document in documents
    ]


@router.get(
    "/{alert_id}",
    response_model=AlertResponse,
)
def get_alert_by_id(
    alert_id: str,
    alert_service: AlertService = Depends(get_alert_service),
) -> AlertResponse:
    try:
        document = alert_service.get_alert_by_id(alert_id)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail=f"MongoDB alert query failed: {error}",
        ) from error

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Alert not found",
        )

    return AlertResponse.from_mongo(document)
