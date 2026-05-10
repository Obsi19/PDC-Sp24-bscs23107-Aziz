import asyncio
import os
import time
from enum import Enum
from typing import Callable, Awaitable, Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

STUDENT_ID = os.getenv("STUDENT_ID", "bscs23107")

app = FastAPI(title="StudySync Circuit Breaker Demo")


@app.middleware("http")
async def add_student_id_header(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception as exc:
        response = JSONResponse(status_code=500, content={"detail": str(exc)})
    response.headers["X-Student-ID"] = STUDENT_ID
    return response


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 2, recovery_timeout: float = 5.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = CircuitState.CLOSED
        self.last_failure_time = 0.0

    def _allow_request(self) -> bool:
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            time_since_failure = time.monotonic() - self.last_failure_time
            if time_since_failure >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False

        # HALF_OPEN allows exactly one trial request.
        return True

    def _record_success(self) -> None:
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def _record_failure(self) -> None:
        self.failure_count += 1
        self.last_failure_time = time.monotonic()

        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.OPEN
        elif self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN

    async def call(self, protected_call: Callable[[], Awaitable[Any]]):
        if not self._allow_request():
            raise HTTPException(status_code=503, detail="Circuit breaker is OPEN")

        try:
            result = await protected_call()
        except Exception:
            self._record_failure()
            raise

        self._record_success()
        return result


breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=5.0)


async def fake_external_llm(prompt: str, fail: bool = False, delay: float = 0.2) -> str:
    """Simulates an external LLM API call."""
    await asyncio.sleep(delay)
    if fail:
        raise RuntimeError("External LLM API failed")
    return f"LLM answer for: {prompt}"


async def call_llm_with_timeout(prompt: str, fail: bool, delay: float) -> str:
    return await asyncio.wait_for(
        fake_external_llm(prompt=prompt, fail=fail, delay=delay),
        timeout=1.0,
    )


def fallback_response(prompt: str, reason: str) -> JSONResponse:
    return JSONResponse(
        status_code=200,
        content={
            "source": "fallback",
            "message": "The AI service is temporarily unavailable. Your request was saved and can be retried later.",
            "prompt": prompt,
            "reason": reason,
            "circuit_state": breaker.state.value,
        },
    )


@app.get("/")
async def root():
    return {"service": "StudySync", "status": "running", "student_id_header": "enabled"}


@app.get("/ask")
async def ask_llm(prompt: str = "Explain distributed systems", fail: bool = False, delay: float = 0.2):
    """
    Protected endpoint.
    - Normal case: returns external LLM response.
    - Failure or timeout: returns fallback instead of hanging the app.
    - Repeated failures open the circuit, causing fast fallback responses.
    """
    try:
        answer = await breaker.call(lambda: call_llm_with_timeout(prompt, fail, delay))
        return {
            "source": "llm",
            "message": answer,
            "circuit_state": breaker.state.value,
        }
    except HTTPException as exc:
        return fallback_response(prompt, exc.detail)
    except Exception as exc:
        return fallback_response(prompt, type(exc).__name__)


@app.post("/reset-circuit")
async def reset_circuit():
    breaker.failure_count = 0
    breaker.state = CircuitState.CLOSED
    breaker.last_failure_time = 0.0
    return {"message": "Circuit reset", "circuit_state": breaker.state.value}
