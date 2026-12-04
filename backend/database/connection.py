import os
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.collection import Collection


def get_mongodb_uri() -> str:
    return os.getenv("MONGODB_URI", "mongodb://localhost:27017")


def get_mongodb_database_name() -> str:
    return os.getenv("MONGODB_DB", "infrapulse")


def get_alerts_collection_name() -> str:
    return os.getenv("MONGODB_ALERTS_COLLECTION", "alerts")


def get_metric_history_collection_name() -> str:
    return os.getenv("MONGODB_METRIC_HISTORY_COLLECTION", "metric_history")


def create_mongo_client() -> MongoClient[Any]:
    return MongoClient(
        get_mongodb_uri(),
        serverSelectionTimeoutMS=5000,
    )


def get_database(client: MongoClient[Any]) -> Database[Any]:
    return client[get_mongodb_database_name()]


def get_alerts_collection(client: MongoClient[Any]) -> Collection[Any]:
    database = get_database(client)
    return database[get_alerts_collection_name()]


def check_mongodb(client: MongoClient[Any]) -> None:
    """Raise the driver's error if MongoDB cannot answer a ping."""
    client.admin.command("ping")
