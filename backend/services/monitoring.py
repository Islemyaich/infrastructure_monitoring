
import time
from docker.errors import NotFound, APIError


class MonitoringService:

    def __init__(self, docker_manager):
        self.client = docker_manager.client

    def get_container_metrics(self, container_name):

        try:
            container = self.client.containers.get(container_name)
            container_id = container.id

            # Stopped containers cannot provide live resource statistics
            if container.status != "running":
                return {
                    "container_id": container_id,
                    "container_name": container_name,
                    "status": container.status,
                    "cpu_percent": None,
                    "memory_usage_bytes": None,
                    "memory_limit_bytes": None,
                    "memory_usage_mb": None,
                    "memory_limit_mb": None,
                    "memory_percent": None,
                    "network_rx_bytes": None,
                    "network_tx_bytes": None,
                    "message": "Container is not running"
                }

            # Get two consecutive Docker statistics samples
            stats_stream = container.stats(
                stream=True,
                decode=True
            )

            try:
                first_stats = next(stats_stream)
                second_stats = next(stats_stream)
            finally:
                stats_stream.close()

            # ---------------- CPU ----------------

            cpu_stats = second_stats["cpu_stats"]
            precpu_stats = first_stats["cpu_stats"]

            cpu_delta = (
                cpu_stats["cpu_usage"]["total_usage"]
                - precpu_stats["cpu_usage"]["total_usage"]
            )

            system_delta = (
                cpu_stats["system_cpu_usage"]
                - precpu_stats["system_cpu_usage"]
            )

            online_cpus = cpu_stats.get("online_cpus")

            if not online_cpus:
                online_cpus = len(
                    cpu_stats["cpu_usage"].get(
                        "percpu_usage", []
                    )
                )

            if system_delta > 0 and cpu_delta >= 0:
                cpu_percent = (
                    cpu_delta / system_delta
                ) * online_cpus * 100
            else:
                cpu_percent = 0.0

            # ---------------- MEMORY ----------------

            memory_stats = second_stats["memory_stats"]

            memory_usage = memory_stats["usage"]
            memory_limit = memory_stats["limit"]

            # Exclude inactive file cache where available
            memory_stats_details = memory_stats.get("stats", {})

            inactive_memory = memory_stats_details.get(
                "inactive_file",
                memory_stats_details.get("total_inactive_file", 0)
            )

            memory_used = max(
                0,
                memory_usage - inactive_memory
            )

            memory_percent = (
                (memory_used / memory_limit) * 100
                if memory_limit > 0 else 0
            )

            # ---------------- NETWORK ----------------

            networks = second_stats.get("networks", {})

            network_rx = sum(
                interface.get("rx_bytes", 0)
                for interface in networks.values()
            )

            network_tx = sum(
                interface.get("tx_bytes", 0)
                for interface in networks.values()
            )

            # ---------------- RESULT ----------------

            return {
                "container_id": container_id,
                "container_name": container_name,
                "status": "running",
                "cpu_percent": round(cpu_percent, 2),
                "memory_usage_bytes": memory_used,
                "memory_limit_bytes": memory_limit,
                "memory_usage_mb": round(
                    memory_used / (1024 * 1024), 2
                ),
                "memory_limit_mb": round(
                    memory_limit / (1024 * 1024), 2
                ),
                "memory_percent": round(
                    memory_percent, 2
                ),
                "network_rx_bytes": network_rx,
                "network_tx_bytes": network_tx,
                "timestamp": time.time()
            }

        except NotFound:
            return None

        except (APIError, StopIteration) as error:
            return {
                "container_id": container_id,
                "container_name": container_name,
                "error": str(error)
            }

    def get_all_metrics(self):

        containers = self.client.containers.list(all=True)

        results = []

        for container in containers:
            metrics = self.get_container_metrics(
                container.name
            )

            if metrics is not None:
                results.append(metrics)

        return results
