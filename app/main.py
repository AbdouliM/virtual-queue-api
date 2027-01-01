from enum import StrEnum
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app import observability


class Service(StrEnum):
    GENERAL = "general"
    PAYMENT = "payment"
    INFORMATION = "information"


class Ticket(BaseModel):
    id: UUID
    service: Service
    number: int
    status: str = "waiting"
    position: int | None = None


class Queue:
    def __init__(self):
        self.waiting: list[Ticket] = []
        self.last_number = 0
        self.now_serving: int | None = None


app = FastAPI(title="Virtual Queue API", version="1.0.0", telemetry=observability.TRACING)
observability.setup(app)

# Tickets are kept in memory: they are lost when the API stops
tickets: dict[UUID, Ticket] = {}
queues = {service: Queue() for service in Service}


def find_ticket(ticket_id: UUID) -> Ticket:
    if ticket_id not in tickets:
        raise HTTPException(404, "Ticket not found")
    ticket = tickets[ticket_id]
    waiting = queues[ticket.service].waiting
    ticket.position = waiting.index(ticket) + 1 if ticket.status == "waiting" else None
    return ticket


# "async def" without "await": requests are handled one at a time
@app.post("/queues/{service}/tickets", status_code=201)
async def take_ticket(service: Service) -> Ticket:
    queue = queues[service]
    queue.last_number += 1
    ticket = Ticket(id=uuid4(), service=service, number=queue.last_number)
    tickets[ticket.id] = ticket
    queue.waiting.append(ticket)
    return find_ticket(ticket.id)


@app.post("/queues/{service}/next")
async def call_next(service: Service) -> Ticket:
    queue = queues[service]
    if not queue.waiting:
        raise HTTPException(404, "Nobody is waiting")
    ticket = queue.waiting.pop(0)
    ticket.status = "called"
    queue.now_serving = ticket.number
    return find_ticket(ticket.id)


@app.get("/queues/{service}")
async def queue_state(service: Service) -> dict:
    queue = queues[service]
    return {"service": service, "waiting": len(queue.waiting), "now_serving": queue.now_serving}


@app.get("/tickets/{ticket_id}")
async def read_ticket(ticket_id: UUID) -> Ticket:
    return find_ticket(ticket_id)


@app.delete("/tickets/{ticket_id}", status_code=204)
async def cancel_ticket(ticket_id: UUID) -> None:
    ticket = find_ticket(ticket_id)
    if ticket.status != "waiting":
        raise HTTPException(409, f"Ticket already {ticket.status}")
    queues[ticket.service].waiting.remove(ticket)
    ticket.status = "cancelled"


@app.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}
