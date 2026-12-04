# InfraPulse Frontend

React dashboard for the InfraPulse FastAPI backend.

## Run locally (Windows PowerShell)

1. From the repository root, start the infrastructure services:

   ```powershell
   docker compose -f infrastructure\docker-compose.yml up -d
   ```

2. In a second terminal at the repository root, start FastAPI:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

3. In a third terminal, install and start the frontend:

   ```powershell
   Set-Location frontend
   npm.cmd install
   npm.cmd run dev
   ```

4. Open the local address printed by Vite (normally `http://localhost:5173`).

The Vite development proxy forwards `/health`, `/containers`, `/metrics`, and
`/api` requests to `http://127.0.0.1:8000`. Set `VITE_BACKEND_URL` in a local
`.env` file in this directory if FastAPI uses a different address. The React
client reads real API responses; it does not fill unavailable metrics with
sample values.

The dashboard polls every 15 seconds. Network RX/TX values are the cumulative
byte counters returned by Docker, not a calculated transfer rate. Container
start, stop, and restart buttons call the existing FastAPI management routes.

## Metric history and comparisons

The Analytics page uses backend endpoints backed by MongoDB:

- `GET /api/metrics/history?container_id=<full-id>&period=24h` returns a
  container's stored samples. Supported periods are `1h`, `24h`, and `7d`.
- `GET /api/metrics/rankings?metric=cpu_percent&period=24h` ranks containers
  by CPU average/peak, memory average/peak, memory used, or network bytes
  received/sent. Network totals are calculated from changes between the
  sampled cumulative Docker counters.
- `GET /containers/{name}/logs?tail=200` returns recent stdout/stderr and the
  exit code, Docker error, OOM-killed flag, and finish time when Docker has
  recorded them. The API caps the request at 500 lines.

The backend stores one snapshot per container every 60 seconds by default in
the MongoDB time-series collection named `metric_history`. It retains samples
for 30 days. Configure `METRIC_HISTORY_INTERVAL_SECONDS`,
`METRIC_HISTORY_RETENTION_DAYS`, and `MONGODB_METRIC_HISTORY_COLLECTION` in the
backend environment to change those defaults. History starts when the backend
begins collecting; existing live metrics are not backfilled. Rankings become
useful after snapshots have accumulated.

For a production frontend hosted on a separate origin, set
`VITE_API_BASE_URL` before building and configure the API host to allow that
origin through CORS or a same-origin reverse proxy.

## Build

```powershell
npm.cmd run build
```
