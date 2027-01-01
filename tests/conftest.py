import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def client():
    """Start each test with empty queues."""
    main.tickets.clear()
    main.queues.update({service: main.Queue() for service in main.Service})
    return TestClient(main.app, raise_server_exceptions=False)
