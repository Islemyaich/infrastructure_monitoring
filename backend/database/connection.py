
import os
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# MongoDB connection URL
MONGO_URL = os.getenv(
    "MONGO_URL",
    "mongodb://127.0.0.1:27017"
)

# Connect to MongoDB
client = MongoClient(
    MONGO_URL,
    serverSelectionTimeoutMS=5000
)

# Select project database
db = client["infra_monitor"]


def test_connection():
    try:
        client.admin.command("ping")
        print("MongoDB connected successfully!")
        print("Database:", db.name)
    except Exception as error:
        print("MongoDB connection failed:", error)

