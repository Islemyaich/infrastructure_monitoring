from copy import deepcopy
from datetime import datetime, timedelta, timezone

from backend.database.indexes import ensure_metric_history_collection
from backend.services.metric_history_service import MetricHistoryService


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, sort_spec, direction=None):
        if isinstance(sort_spec, str):
            sort_spec = [(sort_spec, direction)]
        for field, order in reversed(sort_spec):
            self.documents.sort(
                key=lambda document: _value(document, field),
                reverse=order == -1,
            )
        return self

    def limit(self, count):
        self.documents = self.documents[:count]
        return self

    def __iter__(self):
        return iter(self.documents)


class FakeCollection:
    def __init__(self, documents=None, aggregate_rows=None):
        self.documents = documents or []
        self.aggregate_rows = aggregate_rows or []
        self.inserted = []
        self.last_pipeline = None

    def insert_many(self, documents, ordered=True):
        self.inserted.extend(deepcopy(documents))

    def find(self, query, projection=None):
        documents = [
            deepcopy(document)
            for document in self.documents
            if _matches(document, query)
        ]
        return FakeCursor(documents)

    def aggregate(self, pipeline):
        self.last_pipeline = pipeline
        return iter(self.aggregate_rows)


class FakeDatabase:
    def __init__(self, existing=()):
        self.existing = list(existing)
        self.collection = object()
        self.created = None

    def list_collection_names(self):
        return self.existing

    def create_collection(self, name, **options):
        self.created = (name, options)
        self.existing.append(name)
        return self.collection

    def __getitem__(self, name):
        return self.collection


def _value(document, path):
    value = document
    for key in path.split("."):
        value = value[key]
    return value


def _matches(document, query):
    for field, condition in query.items():
        try:
            value = _value(document, field)
        except KeyError:
            return False
        if isinstance(condition, dict):
            for operator, expected in condition.items():
                if operator == "$gte" and value < expected:
                    return False
                if operator == "$lte" and value > expected:
                    return False
                if operator == "$type" and not isinstance(value, (int, float)):
                    return False
        elif value != condition:
            return False
    return True


def make_snapshot(name, container_id, captured_at, **fields):
    return {
        "container": {"id": container_id, "name": name},
        "captured_at": captured_at,
        "status": "running",
        **fields,
    }


def test_ensure_metric_history_creates_timeseries_with_retention():
    database = FakeDatabase()

    collection = ensure_metric_history_collection(
        database,
        "metric_history",
        30 * 24 * 60 * 60,
    )

    assert collection is database.collection
    assert database.created == (
        "metric_history",
        {
            "timeseries": {
                "timeField": "captured_at",
                "metaField": "container",
                "granularity": "minutes",
            },
            "expireAfterSeconds": 30 * 24 * 60 * 60,
        },
    )


def test_ensure_metric_history_reuses_existing_collection():
    database = FakeDatabase(existing=["metric_history"])

    collection = ensure_metric_history_collection(
        database,
        "metric_history",
        30 * 24 * 60 * 60,
    )

    assert collection is database.collection
    assert database.created is None


def test_store_snapshots_preserves_real_values_and_skips_errors():
    collection = FakeCollection()
    service = MetricHistoryService(collection)
    sample_time = 1_700_000_000.0

    count = service.store_snapshots(
        [
            {
                "container_id": "full-id",
                "container_name": "web",
                "status": "running",
                "timestamp": sample_time,
                "cpu_percent": 41.5,
                "memory_usage_bytes": 100_000,
                "memory_limit_bytes": 200_000,
                "memory_percent": 50.0,
                "network_rx_bytes": 300,
                "network_tx_bytes": 400,
            },
            {"container_id": "broken", "container_name": "bad", "error": "sample failed"},
        ]
    )

    assert count == 1
    stored = collection.inserted[0]
    assert stored["container"] == {"id": "full-id", "name": "web"}
    assert stored["captured_at"] == datetime.fromtimestamp(sample_time, timezone.utc)
    assert stored["memory_usage_bytes"] == 100_000
    assert stored["network_tx_bytes"] == 400


def test_network_rankings_sum_counter_deltas_and_handle_resets():
    start = datetime.now(timezone.utc) - timedelta(minutes=4)
    samples = [
        make_snapshot("web", "id-1", start, network_rx_bytes=100),
        make_snapshot("web", "id-1", start + timedelta(minutes=1), network_rx_bytes=150),
        make_snapshot("web", "id-1", start + timedelta(minutes=2), network_rx_bytes=10),
        make_snapshot("web", "id-1", start + timedelta(minutes=3), network_rx_bytes=30),
    ]
    service = MetricHistoryService(FakeCollection(documents=samples))

    rankings = service.get_rankings(
        "network_rx_bytes",
        start,
        start + timedelta(minutes=4),
    )

    assert rankings == [
        {
            "container_id": "id-1",
            "container_name": "web",
            "metric": "network_rx_bytes",
            "total_bytes": 80,
            "samples": 4,
            "average": None,
            "peak": None,
        }
    ]


def test_cpu_rankings_use_average_and_peak_aggregation():
    collection = FakeCollection(
        aggregate_rows=[
            {
                "_id": {"id": "id-1", "name": "web"},
                "average": 55.0,
                "peak": 90.0,
                "samples": 5,
            }
        ]
    )
    service = MetricHistoryService(collection)
    end = datetime.now(timezone.utc)
    rankings = service.get_rankings("cpu_percent", end - timedelta(hours=1), end)

    assert rankings[0]["container_name"] == "web"
    assert rankings[0]["average"] == 55.0
    assert rankings[0]["peak"] == 90.0
    assert collection.last_pipeline[1]["$group"]["average"] == {"$avg": "$cpu_percent"}
