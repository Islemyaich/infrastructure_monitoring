
import docker
from docker.errors import NotFound


class DockerManager:

    def __init__(self):
        self.client = None
        try:
            self.client = docker.from_env()
            self.client.ping()
            print("Connected to Docker Engine successfully!")

        except Exception as error:
            if self.client is not None:
                try:
                    self.client.close()
                except Exception:
                    pass
            raise RuntimeError(
                f"Could not connect to Docker: {error}"
            ) from error

    def close(self):
        if self.client is not None:
            self.client.close()

    def list_containers(self):
        containers = self.client.containers.list(all=True)

        return [
            {
                "id": container.short_id,
                "name": container.name,
                "status": container.status,
                "image": container.image.tags
            }
            for container in containers
        ]

    def get_container(self, name):
        try:
            container = self.client.containers.get(name)

            return {
                "id": container.short_id,
                "name": container.name,
                "status": container.status,
                "image": container.image.tags
            }

        except NotFound:
            return None

    def get_container_logs(self, name, tail=200):
        """Return recent logs and Docker's last known termination details."""
        container = self.client.containers.get(name)
        container.reload()
        state = container.attrs.get("State", {})
        raw_logs = container.logs(
            stdout=True,
            stderr=True,
            timestamps=True,
            tail=tail,
        )
        return {
            "id": container.short_id,
            "name": container.name,
            "status": state.get("Status", container.status),
            "exit_code": state.get("ExitCode"),
            "error": state.get("Error") or None,
            "oom_killed": state.get("OOMKilled", False),
            "finished_at": state.get("FinishedAt") or None,
            "logs": raw_logs.decode("utf-8", errors="replace"),
        }

    def start_container(self, name):
        try:
            container = self.client.containers.get(name)
            container.start()
            return f"{name} started successfully"

        except NotFound:
            return f"Container {name} not found"

    def stop_container(self, name):
        try:
            container = self.client.containers.get(name)
            container.stop()
            return f"{name} stopped successfully"

        except NotFound:
            return f"Container {name} not found"

    def restart_container(self, name):
        try:
            container = self.client.containers.get(name)
            container.restart()
            return f"{name} restarted successfully"

        except NotFound:
            return f"Container {name} not found"
