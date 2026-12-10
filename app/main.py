"""Task Management API: a minimal FastAPI application used for the DevOps labs With CI-CD."""

import asyncio
import logging
import random
import socket
import time
import uuid
from typing import Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from logging_setup import request_id_var, setup_logging

setup_logging()
logger = logging.getLogger("app")

app = FastAPI(title="Task Management API")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Tag the request with an id, log one line per request, echo the id back.

    The id comes from nginx (X-Request-ID); when the app is called directly
    a new one is generated, so every log line can always be correlated.
    """
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    token = request_id_var.set(request_id)
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # pylint: disable=broad-exception-caught
        logger.exception("unhandled error")
        response = JSONResponse(
            {"detail": "Internal Server Error", "request_id": request_id},
            status_code=500,
        )
    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    status = response.status_code
    level = (
        logging.ERROR
        if status >= 500
        else logging.WARNING if status >= 400 else logging.INFO
    )
    logger.log(
        level,
        "%s %s %s",
        request.method,
        request.url.path,
        status,
        extra={
            "fields": {
                "method": request.method,
                "path": request.url.path,
                "status": status,
                "duration_ms": duration_ms,
                "client": request.client.host if request.client else None,
            }
        },
    )
    request_id_var.reset(token)
    response.headers["X-Request-ID"] = request_id
    return response


# Allow the frontend (e.g. a Next.js dev server on another origin) to call this
# API directly from the browser. Tighten allow_origins to your frontend's exact
# origin(s) before deploying to production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class Operands(BaseModel):
    """Two numeric operands for the arithmetic endpoints."""

    a: float
    b: float


class Item(BaseModel):
    """An item stored in memory."""

    name: str
    description: Optional[str] = None


items: Dict[int, Item] = {
    1: Item(name="item1", description="first item"),
    2: Item(name="item2", description="second item"),
    3: Item(name="item3", description="third item"),
}

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def root() -> dict:
    """Health check: confirms the application is running."""
    return {"message": "it works !"}


@app.get("/addition")
def addition(a: int, b: int) -> dict:
    """Return the sum of a and b."""
    return {"result a+b=": a + b, "developer": "Dev1"}


@app.get("/soustraction")
def soustraction(a: int, b: int) -> dict:
    """Return the difference a - b."""
    return {"result a-b=": a - b, "developer": "Dev1"}


def current_ip() -> str:
    """IP address of the network interface connected to the Internet."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


@app.get("/greeting")
def greeting(name: str) -> dict:
    """Greet the caller and report the host name and IP of the server."""
    return {
        "message": f"Hello, {name}",
        "developer": "Dev2",
        "hostname": socket.gethostname(),
        "IP": current_ip(),
    }


@app.post("/multiply")
def multiply(op: Operands) -> dict:
    """Return the product of the two operands."""
    return {"result a*b=": op.a * op.b, "developer": "Dev1"}


@app.post("/divide")
def divide(op: Operands) -> dict:
    """Return a / b, or HTTP 400 when b is zero."""
    if op.b == 0:
        logger.warning("division by zero attempted", extra={"fields": {"a": op.a}})
        raise HTTPException(status_code=400, detail="Division by zero")
    return {"result a/b=": op.a / op.b, "developer": "Dev2"}


@app.get("/items")
def list_items() -> List[dict]:
    """List every stored item with its id."""
    return [{"id": k, **v.model_dump()} for k, v in items.items()]


@app.delete("/remove/{item_id}")
def remove(item_id: int) -> dict:
    """Delete an item by id, or HTTP 404 when it does not exist."""
    if item_id not in items:
        logger.warning("item not found", extra={"fields": {"item_id": item_id}})
        raise HTTPException(status_code=404, detail="Item not found")
    del items[item_id]
    return {"deleted": item_id, "developer": "Dev1"}


@app.get("/secure")
async def secure_endpoint(api_key: str = Header(...)) -> dict:
    """Protect access using a static API key passed in the api-key header."""
    if api_key != "mysecretkey":
        raise HTTPException(status_code=401, detail="Unauthorized")
    return {"message": "Welcome to the secure endpoint!"}


@app.get("/slow")
async def slow(max_ms: int = 800) -> dict:
    """Answer after a random delay, to give the latency panels something to show."""
    delay_ms = random.randint(50, max(50, max_ms))
    await asyncio.sleep(delay_ms / 1000)
    return {"slept_ms": delay_ms}


@app.get("/fail")
def fail() -> dict:
    """Raise an unhandled error on purpose (demo of a 500 with its traceback)."""
    raise RuntimeError("simulated failure")
