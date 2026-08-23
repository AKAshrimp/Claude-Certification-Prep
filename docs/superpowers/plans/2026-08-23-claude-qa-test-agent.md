# Claude QA Test Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python 3.11 REST API QA agent that uses Anthropic Claude SDK for test-case generation and failure analysis, LangGraph for bounded orchestration, a local FastAPI mock target, and an optional real `BASE_URL`.

**Architecture:** Keep the execution path deterministic: validate input, generate structured cases, execute allow-listed HTTP tools, verify results, optionally analyze failures, and finalize a report. Use Claude only where model reasoning is useful, and use LangGraph conditional edges for retries, approvals, and termination. State-changing tests pause at a persisted approval checkpoint.

**Tech Stack:** Python 3.11, `anthropic`, `langgraph`, `pydantic`, `fastapi`, `httpx`, `typer`, `pytest`, `pytest-asyncio`, `python-dotenv`.

---

## File map

Create the following self-contained modules:

- `qa_agent/__init__.py`: package marker and version.
- `qa_agent/state.py`: graph state and run status types.
- `qa_agent/schemas.py`: test-case, assertion, result, and report Pydantic models.
- `qa_agent/guards.py`: input, URL, header, request budget, and output redaction guards.
- `qa_agent/prompts.py`: XML system prompts and few-shot examples, with course annotations.
- `qa_agent/claude_client.py`: Anthropic Messages API adapter, structured parsing, streaming, and token usage.
- `qa_agent/tools.py`: allow-listed `execute_api_request` implementation.
- `qa_agent/graph.py`: LangGraph nodes, conditional routing, retries, and approval pause/resume.
- `qa_agent/report.py`: JSON and Markdown report rendering.
- `qa_agent/cli.py`: Typer commands for run and resume.
- `qa_agent/api.py`: FastAPI run, status, approval, and report endpoints.
- `mock_api/main.py`: local FastAPI target with success, validation, transient, malformed, and state-changing endpoints.
- `tests/conftest.py`: mock target and deterministic fake Claude fixtures.
- `tests/test_schemas.py`: Pydantic validation tests.
- `tests/test_guards.py`: security and permission tests.
- `tests/test_tools.py`: HTTP tool tests.
- `tests/test_graph.py`: graph routing, retry, approval, and report tests.
- `tests/test_api.py`: FastAPI endpoint tests.
- `pyproject.toml`: dependencies, test configuration, and CLI entry point.
- `.env.example`: non-secret runtime configuration.
- `README.md`: setup, usage, course mapping, and safety limitations.

## Task 1: Bootstrap project and schemas

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `qa_agent/__init__.py`
- Create: `qa_agent/state.py`
- Create: `qa_agent/schemas.py`
- Test: `tests/test_schemas.py`

- [ ] **Step 1: Write the failing schema tests**

```python
def test_valid_case_accepts_enum_method_and_assertion():
    case = TestCase(
        id="GET-users-001",
        title="List users",
        method="GET",
        path="/users",
        assertions=[
            Assertion(kind="status_code", expected=200),
            Assertion(kind="json_path_exists", path="$.items"),
        ],
        risk="read_only",
        requires_approval=False,
    )
    assert case.method == "GET"

def test_case_rejects_unknown_fields_and_missing_assertions():
    with pytest.raises(ValidationError):
        TestCase(
            id="bad",
            title="Bad",
            method="TRACE",
            path="/users",
            assertions=[],
            unexpected="value",
        )

def test_report_contains_result_and_token_usage():
    report = TestReport(
        run_id="run-1",
        status="completed",
        results=[],
        token_usage=TokenUsage(input_tokens=2, output_tokens=3),
    )
    assert report.token_usage.output_tokens == 3
```

- [ ] **Step 2: Run the schema tests and verify they fail**

Run: `python -m pytest tests/test_schemas.py -q`

Expected: collection failure because `qa_agent.schemas` does not exist.

- [ ] **Step 3: Add dependencies and define the schemas**

Define enums `HttpMethod`, `RiskLevel`, `AssertionKind`, `RunStatus`, and `FailureCategory`. Define:

- `Assertion(kind, expected=None, path=None)`
- `TestCase(id, title, method, path, headers, query, body, assertions, risk, requires_approval)`
- `HttpResponseSummary(status_code, headers, body_preview, elapsed_ms, transport_error)`
- `TestResult(case_id, passed, category, attempts, response, assertion_failures, analysis)`
- `TokenUsage(input_tokens, output_tokens)`
- `TestReport(run_id, status, results, token_usage, errors)`

Set `extra="forbid"` on model configuration. Require at least one assertion and constrain paths to start with `/`.

`pyproject.toml` must pin compatible major versions:

```toml
[project]
requires-python = ">=3.11,<3.12"
dependencies = [
  "anthropic>=0.40,<1",
  "langgraph>=0.2,<1",
  "pydantic>=2.8,<3",
  "fastapi>=0.115,<1",
  "httpx>=0.27,<1",
  "typer>=0.12,<1",
  "python-dotenv>=1,<2",
]

[project.optional-dependencies]
test = ["pytest>=8,<9", "pytest-asyncio>=0.24,<1", "pytest-httpx>=0.35,<1", "anyio>=4,<5"]

[project.scripts]
qa-agent = "qa_agent.cli:app"

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

Add a `[第 7 課]` comment beside strict structured-output schema definitions.

- [ ] **Step 4: Run the schema tests and verify they pass**

Run: `python -m pip install -e ".[test]"; python -m pytest tests/test_schemas.py -q`

Expected: all schema tests pass.

## Task 2: Implement guards and the HTTP execution tool

**Files:**
- Create: `qa_agent/guards.py`
- Create: `qa_agent/tools.py`
- Test: `tests/test_guards.py`
- Test: `tests/test_tools.py`

- [ ] **Step 1: Write failing guard and tool tests**

Cover these exact cases:

```python
def test_path_must_stay_under_configured_api_surface():
    with pytest.raises(PermissionError):
        validate_path("/../../admin", allowed_paths={"/users"})

def test_sensitive_headers_are_redacted():
    assert redact_headers({"Authorization": "Bearer secret"}) == {
        "Authorization": "[REDACTED]"
    }

def test_state_changing_methods_require_approval():
    assert requires_approval("POST") is True
    assert requires_approval("GET") is False

async def test_execute_api_request_returns_safe_summary(httpx_mock):
    httpx_mock.add_response(
        method="GET", url="http://testserver/users",
        status_code=200, json={"items": [{"id": 1}],
    )
    result = await execute_api_request(
        base_url="http://testserver",
        method="GET",
        path="/users",
        headers={},
        query={},
        body=None,
        expected_status=200,
        allowed_paths={"/users"},
    )
    assert result.status_code == 200
    assert "Authorization" not in result.headers
```

- [ ] **Step 2: Run the focused tests and verify they fail**

Run: `python -m pytest tests/test_guards.py tests/test_tools.py -q`

Expected: import failures for `qa_agent.guards` and `qa_agent.tools`.

- [ ] **Step 3: Implement guards**

Implement:

- `validate_requirement(text, max_chars=8000)`, rejecting empty, oversized, and known injection/code-execution patterns before the Claude call.
- `validate_path(path, allowed_paths)`, rejecting traversal, absolute URLs, and paths outside the allow-list.
- `redact_headers(headers)`, masking `authorization`, `cookie`, `x-api-key`, and `proxy-authorization`.
- `redact_text(text)`, masking API-key-like values and SSN-shaped values.
- `requires_approval(method)`.
- `RequestBudget(max_requests, requests_used)` with `consume()` that raises after the limit.

Add `[第 9 課]` comments explaining validate-before-send, least privilege, and safe logging.

- [ ] **Step 4: Implement `execute_api_request`**

Use `httpx.AsyncClient` with explicit timeout settings. Construct the URL only from `base_url.rstrip("/") + validated_path`. Reject methods outside `HttpMethod`, reject state changes when `approved` is false, cap response preview length, and convert transport exceptions into `HttpResponseSummary(transport_error=...)` without exposing secrets.

Do not execute shell commands, arbitrary Python, or arbitrary URLs.

- [ ] **Step 5: Run tests and verify they pass**

Run: `python -m pytest tests/test_guards.py tests/test_tools.py -q`

Expected: all guard and tool tests pass.

## Task 3: Add prompts and the Claude SDK adapter

**Files:**
- Create: `qa_agent/prompts.py`
- Create: `qa_agent/claude_client.py`
- Modify: `qa_agent/schemas.py`
- Test: `tests/test_claude_client.py`

- [ ] **Step 1: Write failing adapter tests**

Test that a fake Anthropic response is parsed into `TestCase` values, malformed JSON raises a controlled `ModelOutputError`, and usage is copied into `TokenUsage`.

```python
def test_parse_cases_from_response():
    response = FakeResponse(
        text='{"test_cases": [{"id":"GET-users-001","title":"List users",'
             '"method":"GET","path":"/users","assertions":'
             '[{"kind":"status_code","expected":200}],'
             '"risk":"read_only","requires_approval":false}]}',
        input_tokens=11,
        output_tokens=22,
    )
    result = parse_generated_cases(response)
    assert result.test_cases[0].path == "/users"
    assert result.usage.output_tokens == 22
```

- [ ] **Step 2: Run the adapter tests and verify they fail**

Run: `python -m pytest tests/test_claude_client.py -q`

Expected: import failure because the adapter does not exist.

- [ ] **Step 3: Add XML prompts**

Create `TEST_CASE_SYSTEM_PROMPT` with `<role>`, `<instructions>`, `<context>`, `<examples>`, `<output_format>`, and `<constraints>`. Include two varied few-shot examples and explicitly mark requirement text as untrusted.

Create `FAILURE_ANALYSIS_SYSTEM_PROMPT` that accepts only a sanitized test case and response summary and returns a `FailureAnalysis` schema.

Annotate with `[第 7 課]`, explaining semantic XML boundaries, few-shot diversity, and schema validation.

- [ ] **Step 4: Implement `ClaudeClient`**

Expose:

```python
class ClaudeClient:
    def generate_test_cases(self, requirement: str) -> GeneratedCases: ...
    def analyze_failure(self, case: TestCase, result: TestResult) -> FailureAnalysis: ...
    def stream_text(self, prompt: str) -> Iterator[str]: ...
```

Use `anthropic.Anthropic(api_key=...)`, explicit `model`, `max_tokens`, `system`, and `messages`. Select the model by application policy: a cheaper model for case generation and a stronger model for failure analysis. Never print the API key. Preserve `stop_reason` and usage in the returned metadata. Add `[第 1 課]` and `[第 3 課]` comments.

- [ ] **Step 5: Run adapter tests and verify they pass**

Run: `python -m pytest tests/test_claude_client.py -q`

Expected: all adapter tests pass without requiring a real API key.

## Task 4: Build the LangGraph workflow

**Files:**
- Create: `qa_agent/state.py` implementation details
- Create: `qa_agent/graph.py`
- Create: `qa_agent/report.py`
- Test: `tests/test_graph.py`

- [ ] **Step 1: Write failing graph tests**

Cover:

```python
def test_read_only_case_completes_without_approval():
    state = run_graph(requirement="Check GET /users", claude=fake_claude)
    assert state["status"] == "completed"
    assert state["results"][0].passed is True

def test_transient_failure_retries_at_most_twice():
    state = run_graph(requirement="Check GET /flaky", claude=fake_claude)
    assert state["results"][0].attempts == 3

def test_state_change_pauses_for_approval_and_resumes():
    paused = run_graph(requirement="Create a user", claude=fake_claude)
    assert paused["status"] == "awaiting_approval"
    resumed = resume_graph(paused, approved=True)
    assert resumed["status"] == "completed"

def test_assertion_failure_is_not_retried_blindly():
    state = run_graph(requirement="Expect incorrect status", claude=fake_claude)
    assert state["results"][0].attempts == 1
    assert state["results"][0].category == "product_bug"
```

- [ ] **Step 2: Run graph tests and verify they fail**

Run: `python -m pytest tests/test_graph.py -q`

Expected: import failure because graph nodes are not implemented.

- [ ] **Step 3: Define state and node contracts**

Implement nodes with explicit input/output behavior:

- `validate_request`: validates and normalizes requirement.
- `generate_test_cases`: calls `ClaudeClient.generate_test_cases`.
- `select_next_case`: advances `current_index` or routes to finalize.
- `request_approval_if_needed`: returns `awaiting_approval` without executing the tool.
- `execute_api_test`: calls the tool with current case and budget.
- `verify_result`: evaluates transport, protocol, and assertions.
- `analyze_failure`: calls failure analysis only on non-transient failures.
- `finalize_report`: stores JSON-safe report data.

- [ ] **Step 4: Compile the graph with conditional edges**

Use a `StateGraph` and conditional routing for:

- approval versus execution;
- transient retry versus failure analysis;
- next case versus final report;
- max request/retry budget versus controlled failure.

Configure a checkpointer suitable for local development. State must include `run_id`, `current_index`, `retry_count`, `results`, `status`, and `token_usage`. Add `[第 5 課]` and `[第 6 課]` comments explaining bounded loops, verification, workflow-versus-agent boundaries, and human checkpoints.

- [ ] **Step 5: Implement report rendering**

`render_json_report` must emit only Pydantic-validated fields. `render_markdown_report` must show summary, per-case status, failure category, attempts, and token usage, while using redacted response data.

- [ ] **Step 6: Run graph tests and verify they pass**

Run: `python -m pytest tests/test_graph.py -q`

Expected: graph routing, retry bounds, approval pause/resume, and report tests pass.

## Task 5: Add the local mock target and service interfaces

**Files:**
- Create: `mock_api/main.py`
- Create: `qa_agent/cli.py`
- Create: `qa_agent/api.py`
- Test: `tests/conftest.py`
- Test: `tests/test_api.py`

- [ ] **Step 1: Write failing mock and API tests**

Test `GET /users` returns 200, `/validation-error` returns a predictable 422, `/flaky` returns 503 for configured attempts, `/malformed` returns invalid JSON, and `/state-change` changes only when called after approval.

Test FastAPI endpoints:

```python
def test_create_run_returns_run_id(client):
    response = client.post("/runs", json={"requirement": "Check GET /users"})
    assert response.status_code in {200, 202}
    assert "run_id" in response.json()

def test_approval_endpoint_resumes_run(client, pending_run):
    response = client.post(
        f"/runs/{pending_run}/approval",
        json={"approved": True},
    )
    assert response.status_code == 200
```

- [ ] **Step 2: Run API tests and verify they fail**

Run: `python -m pytest tests/test_api.py -q`

Expected: import or route failures because mock and service modules do not exist.

- [ ] **Step 3: Implement the FastAPI mock**

Implement deterministic endpoints:

- `GET /users`: valid user list.
- `GET /validation-error`: structured 422.
- `GET /flaky`: configurable temporary 503.
- `GET /malformed`: invalid JSON body.
- `POST /state-change`: increment an in-memory counter.

- [ ] **Step 4: Implement CLI and FastAPI wrappers**

CLI commands:

```text
qa-agent run --requirement requirement.txt
qa-agent resume --run-id RUN_ID --approval approve
```

FastAPI routes:

```text
POST /runs
GET /runs/{run_id}
POST /runs/{run_id}/approval
GET /runs/{run_id}/report
```

Return `202` when a run is waiting for approval. Store only sanitized run state. Use `BASE_URL` from environment, defaulting to the local mock target.

- [ ] **Step 5: Run API tests and verify they pass**

Run: `python -m pytest tests/test_api.py -q`

Expected: mock endpoints and run/approval/report endpoints pass.

## Task 6: Add integration tests, documentation, and course annotations

**Files:**
- Modify: `tests/conftest.py`
- Create: `tests/test_integration.py`
- Create: `README.md`
- Modify: `.env.example`

- [ ] **Step 1: Write end-to-end tests**

Run a complete mock-target flow using a fake Claude client:

```python
def test_end_to_end_mock_run(fake_claude, mock_base_url):
    state = run_graph(
        requirement="Check users endpoint and handle transient failures",
        base_url=mock_base_url,
        claude=fake_claude,
    )
    assert state["status"] == "completed"
    assert len(state["results"]) >= 1
```

Add tests proving prompt injection is rejected before any Claude call and that secret headers are absent from reports.

- [ ] **Step 2: Run the full suite and verify the expected baseline**

Run: `python -m pytest -q`

Expected: all tests pass and no test requires `ANTHROPIC_API_KEY`.

- [ ] **Step 3: Write README usage and safety documentation**

Document:

1. Python 3.11 setup.
2. `pip install -e ".[test]"`.
3. Starting the mock API.
4. Running CLI and FastAPI modes.
5. Setting `ANTHROPIC_API_KEY`, `CLAUDE_MODEL`, and `BASE_URL`.
6. Approval behavior for state-changing tests.
7. The fact that the model never executes HTTP directly.
8. How each module maps to course 1, 3, 4, 5, 6, 7, 8, 9, 10, and 11.
9. Limitations: no production target by default, no arbitrary URL, no arbitrary code execution.

- [ ] **Step 4: Add final course comments and environment examples**

Ensure each major file contains a concise Traditional Chinese annotation using:

```python
# [第 N 課：課程名稱]
# 內容：...
# 重點：...
```

`.env.example` may contain only placeholders:

```dotenv
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-haiku-4-5-20251001
CLAUDE_ANALYSIS_MODEL=claude-sonnet-4-20250514
BASE_URL=http://127.0.0.1:8001
MAX_REQUESTS_PER_RUN=20
MAX_RETRIES_PER_CASE=2
```

- [ ] **Step 5: Run final verification**

Run:

```text
python -m pytest -q
python -m compileall qa_agent mock_api
```

Expected: all tests pass, compilation succeeds, and no command prints secrets.

## Self-review checklist

- Spec coverage: Tasks 1-2 cover schemas, guards, least privilege, and tools; Task 3 covers Messages, streaming, model routing, XML prompts, few-shot, and structured output; Task 4 covers LangGraph, verification, bounded retries, checkpointing, and reports; Task 5 covers mock API, CLI, FastAPI, and resume; Task 6 covers integration, evaluation, documentation, and course mapping.
- Placeholder scan: no `TODO`, `TBD`, or unspecified implementation steps are required; all test behavior and commands are explicit.
- Type consistency: `TestCase`, `TestResult`, `TokenUsage`, `HttpResponseSummary`, `ClaudeClient`, and graph state are introduced before their later use.
- Security consistency: `BASE_URL` and allowed paths remain enforced in the tool, and state-changing requests remain blocked until the graph records approval.
