from copy import deepcopy

from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from backend.services.alert_service import AlertService


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, field, direction):
        reverse = direction == -1
        self.documents.sort(
            key=lambda document: document.get(field),
            reverse=reverse,
        )
        return self.documents

    def __iter__(self):
        return iter(self.documents)


class FakeCollection:
    def __init__(self):
        self.documents = []

    def insert_one(self, document):
        for existing in self.documents:
            if (
                existing["status"] == "active"
                and document["status"] == "active"
                and existing["container_id"] == document["container_id"]
                and existing["alert_type"] == document["alert_type"]
            ):
                raise DuplicateKeyError("duplicate active alert")

        stored = deepcopy(document)
        stored["_id"] = ObjectId()
        self.documents.append(stored)
        return type("InsertResult", (), {"inserted_id": stored["_id"]})()

    def find_one(self, query):
        for document in self.documents:
            if self._matches(document, query):
                return deepcopy(document)
        return None

    def find_one_and_update(self, query, update, return_document=None):
        for document in self.documents:
            if self._matches(document, query):
                document.update(update["$set"])
                return deepcopy(document)
        return None

    def find(self, query):
        documents = [
            deepcopy(document)
            for document in self.documents
            if self._matches(document, query)
        ]
        return FakeCursor(documents)

    @staticmethod
    def _matches(document, query):
        for key, value in query.items():
            if document.get(key) != value:
                return False
        return True


def make_service():
    collection = FakeCollection()
    return AlertService(collection), collection


def test_create_update_and_resolve_alert():
    service, _ = make_service()
    created = service.create_alert(
        "container-1",
        "server-1",
        "HIGH_CPU",
        "warning",
        "cpu_percent",
        90,
        80,
        "CPU warning",
    )

    updated = service.update_alert(
        created["_id"],
        severity="critical",
        current_value=98,
        threshold=95,
        message="CPU critical",
        container_name="server-1",
    )
    assert updated["severity"] == "critical"
    assert updated["status"] == "active"

    resolved = service.resolve_alert(
        created["_id"],
        "CPU recovered",
    )
    assert resolved["status"] == "resolved"
    assert resolved["resolved_at"] is not None


def test_duplicate_active_create_updates_existing_alert():
    service, _ = make_service()

    service.create_alert(
        "container-1",
        "server-1",
        "HIGH_CPU",
        "warning",
        "cpu_percent",
        90,
        80,
        "CPU warning",
    )
    duplicate = service.create_alert(
        "container-1",
        "server-1",
        "HIGH_CPU",
        "critical",
        "cpu_percent",
        98,
        95,
        "CPU critical",
    )

    assert duplicate["severity"] == "critical"
    assert len(service.get_active_alerts()) == 1


def test_active_and_history_filters():
    service, _ = make_service()
    created = service.create_alert(
        "container-1",
        "server-1",
        "HIGH_MEMORY",
        "critical",
        "memory_percent",
        97,
        95,
        "Memory critical",
    )

    service.resolve_alert(created["_id"])

    assert service.get_active_alerts() == []
    history = service.get_alert_history(status="resolved")
    assert len(history) == 1
    assert history[0]["container_id"] == "container-1"


def test_alerts_remain_accessible_after_service_restart():
    first_service, collection = make_service()
    first_service.create_alert(
        "container-1",
        "server-1",
        "CONTAINER_STOPPED",
        "critical",
        "status",
        0,
        0,
        "Container stopped",
    )

    restarted_service = AlertService(collection)

    active = restarted_service.get_active_alerts()
    assert len(active) == 1
    assert active[0]["alert_type"] == "CONTAINER_STOPPED"
