from uuid import uuid4


def take(client, service="general"):
    response = client.post(f"/queues/{service}/tickets")
    assert response.status_code == 201
    return response.json()


def test_take_tickets(client):
    first, second = take(client), take(client)
    assert (first["number"], first["position"], first["status"]) == (1, 1, "waiting")
    assert (second["number"], second["position"]) == (2, 2)
    assert take(client, "payment")["position"] == 1


def test_unknown_service(client):
    assert client.post("/queues/unknown/tickets").status_code == 422


def test_next_calls_in_arrival_order(client):
    first, second = take(client), take(client)
    called = client.post("/queues/general/next").json()
    assert (called["id"], called["status"], called["position"]) == (first["id"], "called", None)
    assert client.get(f"/tickets/{second['id']}").json()["position"] == 1


def test_next_on_empty_queue(client):
    assert client.post("/queues/general/next").status_code == 404


def test_cancelled_ticket_is_skipped(client):
    first, second = take(client), take(client)
    assert client.delete(f"/tickets/{first['id']}").status_code == 204
    assert client.delete(f"/tickets/{first['id']}").status_code == 409
    assert client.post("/queues/general/next").json()["id"] == second["id"]


def test_unknown_ticket(client):
    assert client.get(f"/tickets/{uuid4()}").status_code == 404


def test_queue_state(client):
    take(client), take(client)
    client.post("/queues/general/next")
    expected = {"service": "general", "waiting": 1, "now_serving": 1}
    assert client.get("/queues/general").json() == expected


def test_health(client):
    assert client.get("/healthz").status_code == 200
