# Alcovia Assistant Tool Service

A FastAPI-based backend exposing eight authorization-aware tools for students, parents and coaches. The service supports student information retrieval, programme FAQ search, session rescheduling, coach escalation and feedback logging.

## Quick Start

Requires Python 3.11+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Start the service:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API documentation: http://127.0.0.1:8000/docs

## API

- `GET /tools` — Discover tools, descriptions and JSON argument schemas.
- `POST /tools/{tool_name}` — Execute a tool.
- `POST /reset` — Restore the original dataset and clear action history.

Example:

```bash
curl -X POST http://127.0.0.1:8000/tools/list_students \
-H "Content-Type: application/json" \
-d '{"caller_id":"P001","role":"parent","args":{}}'
```

Responses follow the specified success/error JSON envelope.

## Design

- **Authorization:** Centralized, deny-by-default student access checks and caller-role validation.
- **Privacy:** Explicit response field allowlists prevent exposure of contact information and internal session notes.
- **Data normalization:** Case-insensitive identifiers and names, normalized dates, timezone-aware comparisons and duplicate session handling.
- **FAQ retrieval:** Deterministic lexical ranking, audience filtering and latest-policy resolution.
- **Actions:** Validate before mutation, protect shared state using a reentrant lock and record successful operations in `actions_log.jsonl`.
- **Tool registry:** Pydantic-generated JSON schemas and model-oriented descriptions.

## Tests

```bash
python -m pytest -q
python -m pytest --cov=app --cov-report=term-missing
```

The test suite covers official sample calls, authorization, malformed requests, privacy, FAQ retrieval, scheduling constraints, concurrent actions and reset behaviour.

## Assumptions and Limitations

- Caller identity is supplied by the authenticated application.
- The clock is fixed using `data/meta.json`.
- Rescheduling enforces the latest FAQ policy, checks scheduling conflicts and counts successful actions in the current calendar month.
- Unauthorized session lookups return `not_found` to avoid revealing resource existence.
- FAQ search uses lexical heuristics rather than an LLM.
- State is maintained in memory within a single server process. Restart and reset restore the original dataset.
- Actions are simulated; no external messages or notifications are sent.
- Production deployment would require persistent transactional storage, authentication middleware and restricted reset access.
