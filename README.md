# Virtual Queue API

A small REST API for a virtual waiting line (clinic, bank, public office).
Visitors take a ticket and follow their position. An agent calls the next visitor.

Built with FastAPI. The report is in [docs/report.md](docs/report.md).

## Run with Docker

You need Docker with Compose.

```powershell
docker compose up --build --wait
```

The interactive documentation is at <http://localhost:8010/docs>.

```powershell
docker compose logs api      # read the logs
docker compose down          # stop
```

## Run without Docker

You need Python 3.12. The commands are for PowerShell.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8010
```

The interactive documentation is at <http://localhost:8010/docs>.

## Run in Kubernetes

You need Docker, [kind](https://kind.sigs.k8s.io) and kubectl.

```powershell
kind create cluster --name virtual-queue
kubectl apply -f k8s
kubectl rollout status deployment/virtual-queue-api
kubectl port-forward service/virtual-queue-api 8020:80
```

The API is at <http://localhost:8020/docs>. Press Ctrl + C to stop the port-forward.

```powershell
kind delete cluster --name virtual-queue
```

## Published image

The pipeline publishes the image after each merge to `main`:

```powershell
docker run --rm -p 8030:8000 ghcr.io/abdoulim/virtual-queue-api:latest
```

## Endpoints

| Method and path | Purpose |
|---|---|
| `POST /queues/{service}/tickets` | Take a ticket |
| `GET /tickets/{id}` | Read its status and position |
| `DELETE /tickets/{id}` | Cancel a waiting ticket |
| `GET /queues/{service}` | People waiting and last number called |
| `POST /queues/{service}/next` | Call the next ticket |
| `GET /healthz` | The API is alive |
| `GET /metrics` | Prometheus metrics |

Services: `general`, `payment`, `information`.

## Examples

```powershell
curl.exe -X POST http://localhost:8010/queues/general/tickets
curl.exe http://localhost:8010/queues/general
curl.exe -X POST http://localhost:8010/queues/general/next
```

Taking a ticket returns:

```json
{
  "id": "87d724fb-1e68-4a82-a176-e278c61a68fd",
  "service": "general",
  "number": 1,
  "status": "waiting",
  "position": 1
}
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```

## Observability

`docker compose up --build --wait` also starts the observability tools:

| Interface | Address |
|---|---|
| Grafana dashboard | <http://localhost:3001/d/virtual-queue> |
| Prometheus | <http://localhost:9091> |
| Raw metrics | <http://localhost:8010/metrics> |

- **Metrics**: request count and response time, collected by Prometheus.
- **Logs**: one JSON line per request, read with `docker compose logs api`. Each line has a `trace_id`.
- **Traces**: one trace per request, sent with OpenTelemetry to Tempo.
  In Grafana, open **Explore**, choose **Tempo** and search for a `trace_id`.

## CI pipeline

Every pull request runs these checks. A merge to `main` runs them again.

| Check | Tool | Fails when |
|---|---|---|
| Test | pytest | a test fails |
| Build image | Docker Compose | the image does not build or the API does not start |
| SAST | Semgrep | a security rule matches the code or the Dockerfile |
| Deploy to Kubernetes and DAST | kind, OWASP ZAP | the API does not start in the cluster, or the scan cannot run |
| Publish image (only on `main`) | GitHub Container Registry | the image cannot be pushed |

The Semgrep and ZAP reports can be downloaded from the page of each workflow run.

## Known limits

- Tickets are kept in memory: they are lost when the API stops, and only one copy of the API can run.
- There is no login: anyone who can reach the API can call the next ticket.
