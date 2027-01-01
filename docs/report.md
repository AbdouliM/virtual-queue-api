# Virtual Queue API: project report

Mayssa Abdouli and Fatma Bouajla

## 1. The service

The Virtual Queue API replaces a paper ticket machine in a clinic, a bank or a public office.
A visitor takes a ticket and follows their position. An agent calls the next visitor.
There are three separate queues: `general`, `payment` and `information`.

The backend is one Python file of about 90 lines, `app/main.py`.

## 2. Architecture

```mermaid
flowchart LR
    user[Visitor or agent] --> api[Queue API]
    prometheus[Prometheus] -- reads /metrics --> api
    api -- sends traces --> tempo[Tempo]
    grafana[Grafana] --> prometheus
    grafana --> tempo
```

| Need | Tool | Why |
|---|---|---|
| API | FastAPI | Little code, and the documentation page is generated |
| Container | Docker, Docker Compose | One command starts the API and its tools |
| CI/CD | GitHub Actions | Runs next to the code and the pull requests |
| Metrics and dashboard | Prometheus, Grafana | Standard tools, seen in the course |
| Tracing | OpenTelemetry, Tempo | Traces are visible in Grafana |
| Security scans | Semgrep, OWASP ZAP | One reads the code, the other tests the running API |
| Kubernetes | kind | A cluster that runs on a laptop and in the pipeline |

## 3. CI/CD pipeline

Each pull request runs these steps. One failure stops the steps that depend on it.

1. **Test**: pytest runs the unit tests.
2. **Build**: the image is built and the API must give a ticket.
3. **SAST**: Semgrep reads the code and the Dockerfile.
4. **Deploy and DAST**: the API is deployed to a temporary Kubernetes cluster, then ZAP scans it.
5. **Publish**: after a merge to `main`, the image is sent to GitHub Container Registry.

GitHub cannot reach a cluster on a laptop, so the automatic deployment uses a temporary cluster.
The local cluster uses the published image and the same manifests.

## 4. Observability

- **Metrics**: `/metrics` gives the number of requests and the response time for each route.
- **Logs**: each request writes one JSON line with its route, status, duration and trace ID.
- **Tracing**: each request creates one trace. The trace ID in the logs finds it in Grafana.
- **Dashboard**: success rate, requests per second, requests by status and response time (p95).

Metrics use the route `/tickets/{ticket_id}` and not the real URL. Otherwise, each ticket would create
a new metric.

## 5. Security

| Scan | Tool | Result |
|---|---|---|
| SAST | Semgrep, rules for Python and Dockerfile | 0 findings |
| DAST | OWASP ZAP, on the API deployed in Kubernetes | 118 checks passed, 2 warnings, 0 failures |

The two warnings are missing HTTP headers: `X-Content-Type-Options` and `Cross-Origin-Resource-Policy`.
They protect web pages in a browser. The risk is low here because the API returns JSON, so we kept them as
a future improvement.

The container does not run as root, and only the needed files enter the image.

## 6. Kubernetes

- A **Deployment** runs the API. Kubernetes calls `/healthz` to know if it is ready, and restarts it if it stops answering.
- A **Service** gives the API a stable address inside the cluster.
- There is one replica, because tickets are kept in memory and two copies would not share them.

## 7. Known limits

- Tickets are lost when the API stops. A database would keep them and allow several replicas.
- There is no login: anyone who can reach the API can call the next ticket.
- Prometheus, Tempo and Grafana run with Docker Compose, not in the Kubernetes cluster.

## 8. Lessons learned

- **The first commit matters.** Our repository was created empty, so `main` did not exist and the first pull request
  could not be opened. We created `main` and moved our branch on top of it.
- **Small pull requests are easier to review.** One pull request per phase gave clear questions and answers.
- **A passing test is not enough.** The pipeline also starts the container and deploys it, which checks
  the Dockerfile and the manifests.
- **Metrics, logs and traces answer different questions**: how many, what happened, and how long one request took.

## 9. Evidence

| Evidence | File |
|---|---|
| Pipeline | [pipeline-ci.png](evidence/pipeline-ci.png) |
| SAST result | [sast-semgrep.png](evidence/sast-semgrep.png) |
| DAST result | [zap-report.png](evidence/zap-report.png) |
| Dashboard | [grafana-dashboard.png](evidence/grafana-dashboard.png) |
| Trace | [tempo-trace.png](evidence/tempo-trace.png) |
| JSON logs | [logs-json.png](evidence/logs-json.png) |
| Metrics endpoint | [metrics.png](evidence/metrics.png) |
| Kubernetes | [kubernetes.png](evidence/kubernetes.png) |
