# InfraPulse

InfraPulse is a Docker container monitoring dashboard. It collects live container status and CPU, memory, and network measurements, detects threshold alerts, stores metric history in MongoDB, and provides a React dashboard for operations and analytics.

## Features

- View containers, current metrics, and container logs.
- Start, stop, and restart containers through the dashboard.
- Detect sustained CPU and memory thresholds and stopped containers.
- Store historical samples in a MongoDB time-series collection with configurable retention.
- Review metric trends and rank containers by resource usage.
- Review active and resolved alerts.

## Architecture

```text
Docker Engine ──► FastAPI backend ──► MongoDB
                         ▲                │
                         │ REST API       │ history and alerts
                         ▼                │
                  React / Vite dashboard ◄┘
```

The backend collects Docker statistics, evaluates alert rules, persists metric history and alerts, and exposes REST endpoints. MongoDB stores `metric_history` and `alerts`. The frontend requests API data and renders the dashboard and analytics views.

## Run locally

Prerequisites: Docker Desktop (or a Docker Engine), Python, and Node.js with npm.

1. Start MongoDB and sample containers from the repository root:

   ```powershell
   docker compose -f infrastructure\docker-compose.yml up -d
   ```

2. Create a Python environment, install the backend dependencies, and run the API:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. In another terminal, run the frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

4. Open the Vite URL printed in the terminal (normally `http://localhost:5173`). The development proxy forwards API requests to `http://127.0.0.1:8000`.

The backend uses the Docker Engine available to the current user. MongoDB defaults to `mongodb://localhost:27017` and database `infrapulse`; see `.env.example` for configuration options. Metric history is sampled every 60 seconds and retained for 30 days by default. Alert monitoring runs every 10 seconds by default.

## API overview

- `GET /health` — backend and dependency health.
- `/containers` — list and manage containers; retrieve container logs.
- `/metrics` — current container measurements.
- `/api/metrics/history` — historical samples for a container and period.
- `/api/metrics/rankings` — resource usage rankings.
- `/api/alerts` — active alerts and alert history.

Interactive API documentation is available at `http://127.0.0.1:8000/docs` while the backend is running.

## Configuration

Copy `.env.example` to `.env` and adjust values as needed. Important settings include `MONGODB_URI`, `MONGODB_DB`, CPU/memory warning and critical thresholds, `MONITORING_INTERVAL`, `METRIC_HISTORY_INTERVAL_SECONDS`, and `METRIC_HISTORY_RETENTION_DAYS`.

More frontend details are in [frontend/README.md](frontend/README.md). A French presentation explaining the NoSQL design is in [docs/presentation_nosql_fr.md](docs/presentation_nosql_fr.md).
