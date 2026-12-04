
from fastapi import APIRouter, Depends, HTTPException

from backend.dependencies import get_docker_manager, get_monitoring_service
from backend.services.docker_manager import DockerManager
from backend.services.monitoring import MonitoringService


router = APIRouter(
    prefix="/metrics",
    tags=["Monitoring"]
)

@router.get("/")
def get_all_metrics(
    manager: DockerManager = Depends(get_docker_manager),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
):
    return monitoring_service.get_all_metrics()


@router.get("/{container_name}")
def get_container_metrics(
    container_name: str,
    manager: DockerManager = Depends(get_docker_manager),
    monitoring_service: MonitoringService = Depends(get_monitoring_service),
):

    metrics = monitoring_service.get_container_metrics(
        container_name
    )

    if metrics is None:
        raise HTTPException(
            status_code=404,
            detail="Container not found"
        )

    if "error" in metrics:
        raise HTTPException(
            status_code=500,
            detail=metrics["error"]
        )

    return metrics
