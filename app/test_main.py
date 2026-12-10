"""Unit tests for the FastAPI application in main.py."""

import json
import logging
import socket

import pytest
from fastapi.testclient import TestClient

import main
from logging_setup import JsonFormatter

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def reset_items():
    """Restore the in-memory items after each test so tests stay independent."""
    saved = dict(main.items)
    yield
    main.items.clear()
    main.items.update(saved)


def test_root():
    """GET / confirms the app is running."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "it works !"}


def test_read_root():
    """GET / includes a message field in its JSON response."""
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()


def test_soustraction():
    """GET /soustraction returns a - b."""
    response = client.get("/soustraction", params={"a": 10, "b": 4})
    assert response.status_code == 200
    assert response.json() == {"result a-b=": 6, "developer": "Dev1"}


def test_soustraction_negative_result():
    """The difference can be negative."""
    response = client.get("/soustraction", params={"a": 3, "b": 8})
    assert response.status_code == 200
    assert response.json()["result a-b="] == -5


def test_soustraction_invalid_input():
    """Non-integer operands are rejected with 422."""
    response = client.get("/soustraction", params={"a": "x", "b": 1})
    assert response.status_code == 422


def test_addition():
    """GET /addition returns a + b."""
    response = client.get("/addition", params={"a": 1, "b": 2})
    assert response.status_code == 200
    assert response.json() == {"result a+b=": 3, "developer": "Dev1"}


def test_greeting():
    """GET /greeting greets by name and reports host information."""
    response = client.get("/greeting", params={"name": "Iyed"})
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Hello, Iyed"
    assert body["developer"] == "Dev2"
    assert body["hostname"] == socket.gethostname()
    assert isinstance(body["IP"], str)


def test_current_ip_without_network(monkeypatch):
    """current_ip falls back to localhost when no network is reachable."""

    class OfflineSocket:  # pylint: disable=too-few-public-methods
        """Socket stub whose connect always fails."""

        def __init__(self, *_args):
            self.closed = False

        def connect(self, _address):
            """Simulate an unreachable network."""
            raise OSError("network unreachable")

        def close(self):
            """Record that the socket was closed."""
            self.closed = True

    monkeypatch.setattr(main.socket, "socket", OfflineSocket)
    assert main.current_ip() == "127.0.0.1"


def test_multiply():
    """POST /multiply returns a * b."""
    response = client.post("/multiply", json={"a": 3, "b": 4})
    assert response.status_code == 200
    assert response.json() == {"result a*b=": 12.0, "developer": "Dev1"}


def test_divide():
    """POST /divide returns a / b."""
    response = client.post("/divide", json={"a": 10, "b": 4})
    assert response.status_code == 200
    assert response.json() == {"result a/b=": 2.5, "developer": "Dev2"}


def test_divide_by_zero():
    """POST /divide with b = 0 returns 400."""
    response = client.post("/divide", json={"a": 1, "b": 0})
    assert response.status_code == 400
    assert response.json() == {"detail": "Division by zero"}


def test_list_items():
    """GET /items lists the three default items."""
    response = client.get("/items")
    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "name": "item1", "description": "first item"},
        {"id": 2, "name": "item2", "description": "second item"},
        {"id": 3, "name": "item3", "description": "third item"},
    ]


def test_remove_item():
    """DELETE /remove/{id} deletes an existing item."""
    response = client.delete("/remove/2")
    assert response.status_code == 200
    assert response.json() == {"deleted": 2, "developer": "Dev1"}
    assert [item["id"] for item in client.get("/items").json()] == [1, 3]


def test_remove_missing_item():
    """DELETE /remove/{id} on an unknown id returns 404."""
    response = client.delete("/remove/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Item not found"}


def test_secure_valid_key():
    """GET /secure succeeds when the expected api-key header is provided."""
    response = client.get("/secure", headers={"api-key": "mysecretkey"})
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to the secure endpoint!"}


def test_secure_invalid_key():
    """GET /secure returns 401 when api-key is invalid."""
    response = client.get("/secure", headers={"api-key": "wrongkey"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}


def test_secure_missing_key():
    """GET /secure returns 422 when the api-key header is missing."""
    response = client.get("/secure")
    assert response.status_code == 422


class ListHandler(logging.Handler):
    """Keep every record emitted, formatted as JSON, for assertions."""

    def __init__(self):
        super().__init__()
        self.setFormatter(JsonFormatter())
        self.lines = []

    def emit(self, record):
        self.lines.append(json.loads(self.format(record)))


@pytest.fixture(name="app_logs")
def fixture_app_logs():
    """Capture the JSON lines written by the "app" logger during a test."""
    handler = ListHandler()
    app_logger = logging.getLogger("app")
    app_logger.addHandler(handler)
    yield handler.lines
    app_logger.removeHandler(handler)


def test_request_id_is_propagated(app_logs):
    """An incoming X-Request-ID is echoed back and written on the log line."""
    response = client.get("/", headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"
    line = app_logs[-1]
    assert line["request_id"] == "abc123"
    assert line["level"] == "info"
    assert line["method"] == "GET"
    assert line["path"] == "/"
    assert line["status"] == 200
    assert line["duration_ms"] >= 0


def test_request_id_is_generated_when_missing():
    """Without X-Request-ID the app generates one."""
    response = client.get("/")
    assert len(response.headers["X-Request-ID"]) == 32


def test_route_logs_carry_the_request_id(app_logs):
    """Logs written inside a route share the request's id; 4xx are warnings."""
    client.post("/divide", json={"a": 1, "b": 0}, headers={"X-Request-ID": "div0"})
    assert [(x["msg"], x["level"], x["request_id"]) for x in app_logs] == [
        ("division by zero attempted", "warning", "div0"),
        ("POST /divide 400", "warning", "div0"),
    ]


def test_remove_missing_item_is_logged(app_logs):
    """The 404 path logs which item was missing."""
    client.delete("/remove/99")
    assert app_logs[0]["item_id"] == 99


def test_slow():
    """GET /slow waits between 50 ms and max_ms."""
    response = client.get("/slow", params={"max_ms": 60})
    assert response.status_code == 200
    assert 50 <= response.json()["slept_ms"] <= 60


def test_fail_returns_500_and_logs_traceback(app_logs):
    """An unhandled error becomes a 500 and is logged with its traceback."""
    response = client.get("/fail", headers={"X-Request-ID": "boom"})
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal Server Error", "request_id": "boom"}
    error, access = app_logs
    assert error["msg"] == "unhandled error"
    assert "RuntimeError: simulated failure" in error["exception"]
    assert access["level"] == "error"
    assert access["status"] == 500
    assert {error["request_id"], access["request_id"]} == {"boom"}
