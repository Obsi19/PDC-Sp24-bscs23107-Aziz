import os
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

STUDENT_ID = os.getenv("STUDENT_ID", "bscs23107")

naive_app = FastAPI(title="StudySync Naive LLM Demo")


@naive_app.middleware("http")
async def add_student_id_header(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception as exc:
        response = JSONResponse(status_code=500, content={"detail": str(exc)})
    response.headers["X-Student-ID"] = STUDENT_ID
    return response


def blocking_external_llm(prompt: str, fail: bool = False, delay: float = 2.0) -> str:
    """Naive blocking call that simulates a slow external LLM API."""
    time.sleep(delay)
    if fail:
        raise RuntimeError("External LLM API failed after blocking the server")
    return f"LLM answer for: {prompt}"


@naive_app.get("/ask")
def ask_llm_naive(prompt: str = "Explain distributed systems", fail: bool = False, delay: float = 2.0):
    answer = blocking_external_llm(prompt=prompt, fail=fail, delay=delay)
    return {"source": "llm", "message": answer}
