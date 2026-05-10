import os
import time

from fastapi.testclient import TestClient

from app import app, breaker, CircuitState
from naive_app import naive_app


STUDENT_ID = os.getenv("STUDENT_ID", "bscs23107")


def reset_breaker():
    breaker.failure_count = 0
    breaker.state = CircuitState.CLOSED
    breaker.last_failure_time = 0.0


def test_naive_llm_failure_blocks_then_errors():
    client = TestClient(naive_app, raise_server_exceptions=False)

    start = time.perf_counter()
    response = client.get("/ask", params={"prompt": "test", "fail": True, "delay": 1.5})
    elapsed = time.perf_counter() - start

    assert elapsed >= 1.5
    assert response.status_code == 500
    assert response.headers["X-Student-ID"] == STUDENT_ID


def test_circuit_breaker_returns_fallback_and_opens_circuit():
    reset_breaker()
    client = TestClient(app)

    first = client.get("/ask", params={"prompt": "test", "fail": True, "delay": 2.0})
    second = client.get("/ask", params={"prompt": "test", "fail": True, "delay": 2.0})

    assert first.status_code == 200
    assert first.json()["source"] == "fallback"
    assert first.headers["X-Student-ID"] == STUDENT_ID

    assert second.status_code == 200
    assert second.json()["source"] == "fallback"
    assert second.json()["circuit_state"] == "OPEN"

    start = time.perf_counter()
    third = client.get("/ask", params={"prompt": "test", "fail": True, "delay": 2.0})
    elapsed = time.perf_counter() - start

    assert third.status_code == 200
    assert third.json()["source"] == "fallback"
    assert third.json()["circuit_state"] == "OPEN"
    assert elapsed < 0.5
    assert third.headers["X-Student-ID"] == STUDENT_ID
