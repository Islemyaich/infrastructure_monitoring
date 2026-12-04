
from docker.errors import DockerException, NotFound
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_docker_manager
from backend.services.docker_manager import DockerManager

router = APIRouter(
    prefix="/containers",
    tags=["Containers"]
)

@router.get("/")
def list_containers(manager: DockerManager = Depends(get_docker_manager)):
    return manager.list_containers()


@router.get("/{name}")
def get_container(
    name: str,
    manager: DockerManager = Depends(get_docker_manager),
):
    container = manager.get_container(name)

    if container is None:
        raise HTTPException(
            status_code=404,
            detail="Container not found"
        )

    return container


@router.get("/{name}/logs")
def get_container_logs(
    name: str,
    tail: int = Query(default=200, ge=1, le=500),
    manager: DockerManager = Depends(get_docker_manager),
):
    try:
        return manager.get_container_logs(name, tail=tail)
    except NotFound as error:
        raise HTTPException(status_code=404, detail="Container not found") from error
    except DockerException as error:
        raise HTTPException(
            status_code=503,
            detail=f"Container logs are unavailable: {error}",
        ) from error


@router.post("/{name}/start")
def start_container(
    name: str,
    manager: DockerManager = Depends(get_docker_manager),
):
    result = manager.start_container(name)

    if "not found" in result:
        raise HTTPException(status_code=404, detail=result)

    return {"message": result}


@router.post("/{name}/stop")
def stop_container(
    name: str,
    manager: DockerManager = Depends(get_docker_manager),
):
    result = manager.stop_container(name)

    if "not found" in result:
        raise HTTPException(status_code=404, detail=result)

    return {"message": result}


@router.post("/{name}/restart")
def restart_container(
    name: str,
    manager: DockerManager = Depends(get_docker_manager),
):
    result = manager.restart_container(name)

    if "not found" in result:
        raise HTTPException(status_code=404, detail=result)

    return {"message": result}
