"""Small deterministic FastAPI service for exercising API QA workflows."""

from fastapi import FastAPI, Request
from fastapi.responses import Response

app = FastAPI(title="QA Agent Mock API")
_flaky_attempts = 0
_state_changes = 0


@app.get("/users")
async def users() -> list[dict[str, object]]:
    return [{"id": 1, "name": "Ada"}, {"id": 2, "name": "Grace"}]


@app.get("/validation-error")
async def validation_error(request: Request) -> Response:
    return Response(
        content='{"detail":[{"loc":["query","email"],"msg":"field required","type":"missing"}]}',
        status_code=422,
        media_type="application/json",
    )


@app.get("/flaky")
async def flaky() -> Response:
    global _flaky_attempts
    _flaky_attempts += 1
    if _flaky_attempts == 1:
        return Response('{"error":"temporary unavailable"}', status_code=503, media_type="application/json")
    return Response('{"ok":true}', media_type="application/json")


@app.get("/malformed")
async def malformed() -> Response:
    return Response("{not valid json", media_type="application/json")


@app.post("/state-change")
async def state_change() -> dict[str, int]:
    global _state_changes
    _state_changes += 1
    return {"count": _state_changes}


def reset_state() -> None:
    """Reset deterministic counters between tests."""
    global _flaky_attempts, _state_changes
    _flaky_attempts = 0
    _state_changes = 0
