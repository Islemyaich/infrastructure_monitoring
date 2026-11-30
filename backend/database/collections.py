
from backend.database.connection import db


def create_indexes():
    """Create indexes for efficient MongoDB queries."""

    # Metrics: retrieve measurements by resource and time
    db.metrics.create_index(
        [("resource_id", 1), ("timestamp", -1)],
        name="resource_metrics_by_time"
    )

    # Events: retrieve recent events
    db.events.create_index(
        [("timestamp", -1)],
        name="events_by_time"
    )

    # Events: filter by severity and time
    db.events.create_index(
        [("severity", 1), ("timestamp", -1)],
        name="events_by_severity"
    )

    # Alerts: retrieve alerts by status and creation date
    db.alerts.create_index(
        [("status", 1), ("created_at", -1)],
        name="alerts_by_status_and_date"
    )

    print("MongoDB indexes created successfully!")


'''Pourquoi créer des index ? Pour accélérer
les recherches, notamment lorsqu'on affichera
les historiques de métriques et les alertes
dans le dashboard.'''