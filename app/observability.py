"""Metrics, JSON logs and traces."""

import json
import logging
import os
import time

from fastapi import FastAPI, Request, Response
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Response time", ["method", "route"])
TECHNICAL_ROUTES = {"/healthz", "/metrics"}  # called by tools, not by users

# FastAPI creates one trace per request with these options
TRACING = {"exclude": lambda scope: scope.get("path") in TECHNICAL_ROUTES, "operation_spans": False}

log = logging.getLogger("queue-api")


async def observe_request(request: Request, call_next) -> Response:
    if request.url.path in TECHNICAL_ROUTES:
        return await call_next(request)
    start, status, error = time.perf_counter(), 500, None
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    except Exception as exc:
        error = repr(exc)
        raise
    finally:
        seconds = time.perf_counter() - start
        # Use the route "/tickets/{ticket_id}", not the real URL of each ticket
        route = getattr(request.scope.get("route"), "path", "unknown")
        REQUESTS.labels(request.method, route, status).inc()
        LATENCY.labels(request.method, route).observe(seconds)
        line = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "level": "ERROR" if status >= 500 else "INFO",
            "method": request.method,
            "route": route,
            "status": status,
            "duration_ms": round(seconds * 1000, 1),
            "trace_id": f"{trace.get_current_span().get_span_context().trace_id:032x}",
        }
        log.info(json.dumps(line | ({"error": error} if error else {})))


def setup(app: FastAPI) -> None:
    log.addHandler(logging.StreamHandler())
    log.setLevel(logging.INFO)

    provider = TracerProvider(resource=Resource.create({"service.name": "queue-api"}))
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    app.middleware("http")(observe_request)

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
