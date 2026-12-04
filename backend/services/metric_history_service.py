from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from pymongo import ASCENDING, DESCENDING


RANKABLE_METRICS = {
    "cpu_percent",
    "memory_percent",
    "memory_usage_bytes",
    "network_rx_bytes",
    "network_tx_bytes",
}
NETWORK_METRICS = {"network_rx_bytes", "network_tx_bytes"}


class MetricHistoryService:
    """Persist Docker measurements and answer historical metric queries."""

    def __init__(self, collection: Any):
        self.collection = collection

    def store_snapshots(self, metrics: Sequence[Mapping[str, Any]]) -> int:
        documents = []
        for metric in metrics:
            if "error" in metric:
                continue

            container_id = metric.get("container_id")
            container_name = metric.get("container_name")
            if not container_id or not container_name:
                continue

            sample_time = metric.get("timestamp")
            if isinstance(sample_time, (int, float)):
                captured_at = datetime.fromtimestamp(
                    sample_time,
                    timezone.utc,
                )
            else:
                captured_at = datetime.now(timezone.utc)

            documents.append(
                {
                    "captured_at": captured_at,
                    "container": {
                        "id": str(container_id),
                        "name": str(container_name),
                    },
                    "status": metric.get("status", "unknown"),
                    "cpu_percent": metric.get("cpu_percent"),
                    "memory_usage_bytes": metric.get("memory_usage_bytes"),
                    "memory_limit_bytes": metric.get("memory_limit_bytes"),
                    "memory_percent": metric.get("memory_percent"),
                    "network_rx_bytes": metric.get("network_rx_bytes"),
                    "network_tx_bytes": metric.get("network_tx_bytes"),
                }
            )

        if not documents:
            return 0

        self.collection.insert_many(documents, ordered=False)
        return len(documents)

    def get_history(
        self,
        container_id: str,
        start: datetime,
        end: datetime,
        *,
        limit: int = 12000,
    ) -> list[Mapping[str, Any]]:
        query = {
            "container.id": container_id,
            "captured_at": {"$gte": start, "$lte": end},
        }
        cursor = self.collection.find(query).sort("captured_at", ASCENDING)
        if hasattr(cursor, "limit"):
            cursor = cursor.limit(limit)
        return list(cursor)

    def get_rankings(
        self,
        metric: str,
        start: datetime,
        end: datetime,
    ) -> list[Mapping[str, Any]]:
        if metric not in RANKABLE_METRICS:
            raise ValueError(f"Unsupported ranking metric: {metric}")

        query = {
            "captured_at": {"$gte": start, "$lte": end},
            "status": "running",
            metric: {"$type": "number"},
        }

        if metric in NETWORK_METRICS:
            return self._network_rankings(metric, query)

        grouped = self.collection.aggregate(
            [
                {"$match": query},
                {
                    "$group": {
                        "_id": "$container",
                        "average": {"$avg": f"${metric}"},
                        "peak": {"$max": f"${metric}"},
                        "samples": {"$sum": 1},
                    }
                },
                {"$sort": {"average": DESCENDING}},
            ]
        )
        return [
            {
                "container_id": row["_id"]["id"],
                "container_name": row["_id"]["name"],
                "metric": metric,
                "average": row["average"],
                "peak": row["peak"],
                "total_bytes": None,
                "samples": row["samples"],
            }
            for row in grouped
        ]

    def _network_rankings(
        self,
        metric: str,
        query: Mapping[str, Any],
    ) -> list[Mapping[str, Any]]:
        cursor = self.collection.find(
            query,
            {"container": 1, "captured_at": 1, metric: 1},
        ).sort(
            [
                ("container.id", ASCENDING),
                ("captured_at", ASCENDING),
            ]
        )

        grouped: dict[str, dict[str, Any]] = {}
        for document in cursor:
            container = document["container"]
            container_id = container["id"]
            ranking = grouped.setdefault(
                container_id,
                {
                    "container_id": container_id,
                    "container_name": container["name"],
                    "metric": metric,
                    "total_bytes": 0,
                    "samples": 0,
                    "_previous_counter": None,
                },
            )
            current_counter = int(document[metric])
            previous_counter = ranking["_previous_counter"]
            if previous_counter is not None:
                if current_counter >= previous_counter:
                    ranking["total_bytes"] += current_counter - previous_counter
                else:
                    # Docker counters can reset when a container restarts.
                    ranking["total_bytes"] += current_counter
            ranking["_previous_counter"] = current_counter
            ranking["samples"] += 1

        rankings = []
        for ranking in grouped.values():
            ranking.pop("_previous_counter")
            ranking["average"] = None
            ranking["peak"] = None
            rankings.append(ranking)
        return sorted(
            rankings,
            key=lambda row: row["total_bytes"],
            reverse=True,
        )
