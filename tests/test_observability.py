import json

from app import main


def test_requests_are_counted(client):
    client.get("/queues/general")
    metrics = client.get("/metrics").text
    assert 'http_requests_total{method="GET",route="/queues/{service}",status="200"}' in metrics
    assert "http_request_duration_seconds_bucket" in metrics


def test_requests_are_logged_as_json_with_a_trace(client, caplog):
    client.get("/queues/general")
    entry = json.loads(caplog.messages[-1])
    assert (entry["level"], entry["route"], entry["status"]) == ("INFO", "/queues/{service}", 200)
    assert int(entry["trace_id"], 16) != 0


def test_errors_are_logged(client, caplog, monkeypatch):
    monkeypatch.setattr(main, "queues", {})
    assert client.get("/queues/general").status_code == 500
    entry = json.loads(caplog.messages[-1])
    assert (entry["level"], entry["status"]) == ("ERROR", 500)
    assert "KeyError" in entry["error"]
