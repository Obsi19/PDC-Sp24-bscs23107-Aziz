Wahaj Aziz - bscs23107

# StudySync Resilient Distributed Systems Demo

Repository name as required by the assignment:

```text
PDC-Sp24-bscs23107-Aziz
```

## Chosen Problem

Part 3 implements the Fault Tolerance problem using a Circuit Breaker pattern with a fallback response.

The project includes:

- `naive_app.py`: baseline version that blocks while waiting for the simulated LLM API.
- `app.py`: fixed version using timeout + circuit breaker + fallback response.
- `test_demo.py`: pytest script that shows the naive failure and the fixed behavior.
- FastAPI middleware that adds the required `X-Student-ID` header to every API response.

## Setup

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

On macOS/Linux, activate with:

```bash
source venv/bin/activate
```

## Important Student ID Step

The student ID is already baked into both apps as `bscs23107`. If you want to override it for any reason, set the environment variable before running:

```bash
set STUDENT_ID=bscs23107
```

On macOS/Linux:

```bash
export STUDENT_ID=bscs23107
```

## Run the fixed app

```bash
uvicorn app:app --reload
```

Open:

```text
http://127.0.0.1:8000/ask?prompt=test&fail=false&delay=0.2
```

To simulate LLM failure:

```text
http://127.0.0.1:8000/ask?prompt=test&fail=true&delay=2
```

After two failed requests, the circuit opens and future failed requests return fallback immediately.

## Run the naive app

```bash
uvicorn naive_app:naive_app --reload --port 8001
```

Open:

```text
http://127.0.0.1:8001/ask?prompt=test&fail=true&delay=2
```

This blocks first and then fails.

## Run tests

```bash
pytest -q
```

The tests prove:

1. The naive app waits for the slow failing LLM call and then returns an error.
2. The fixed app returns a fallback response.
3. After repeated failures, the circuit breaker opens and responds quickly.
4. API responses include the required `X-Student-ID: bscs23107` header.

## Demo Video Script

1. Start the naive app on port 8001.
2. Open `/ask?prompt=test&fail=true&delay=2` and show that it waits and then fails.
3. Start the fixed app on port 8000.
4. Open `/ask?prompt=test&fail=true&delay=2` twice and show fallback responses.
5. Open it a third time and show that fallback returns immediately because the circuit is open.
6. Show the response headers and highlight `X-Student-ID: bscs23107`.
