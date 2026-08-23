# Claude QA Test Agent

## Anthropic Claude Certified Developer – Foundations (CCDV-F) study project

This project is a small learning application that uses Claude to propose API
tests, validates those tests with Pydantic, executes safe HTTP requests, and
produces a redacted report.

You can use it in two ways:

1. **CLI mode**: easiest for learning and local experiments.
2. **FastAPI mode**: exposes the same workflow through HTTP endpoints.

The project also includes a deterministic mock API, so you can learn and run
the tests without a real production API or an Anthropic API key.

## What happens during a QA run?

```text
Requirement text
      |
      v
Safety checks
      |
      v
Claude or local deterministic client proposes TestCase objects
      |
      v
Pydantic validates method, path, assertions, and risk
      |
      v
Approval pause for POST/PUT/PATCH/DELETE
      |
      v
Safe HTTP tool calls the allow-listed endpoint
      |
      v
Assertions are checked and a redacted report is returned
```

The model does **not** call HTTP directly. Python code performs the final
validation and request.

## Project structure

```text
project/
├── qa_agent/
│   ├── schemas.py          Data models and enums
│   ├── guards.py           Input safety and secret redaction
│   ├── tools.py            Allow-listed HTTP execution
│   ├── prompts.py          XML-structured Claude prompts
│   ├── claude_client.py    Anthropic Messages API adapter
│   ├── graph.py            LangGraph workflow and retry logic
│   ├── report.py           JSON/Markdown report helpers
│   ├── checkpoint_store.py Local lifecycle checkpoints
│   ├── cli.py              qa-agent run/resume commands
│   └── api.py              FastAPI run lifecycle endpoints
├── mock_api/
│   └── main.py             Safe local API target for practice
├── tests/                  Unit, integration, API, and security tests
├── .env.example            Configuration template
└── pyproject.toml          Dependencies and test configuration
```

## Setup on Windows

Open PowerShell in the `project` folder:

```powershell
cd "C:\Users\USER\Desktop\Claude Certified Developer (CCDV-F) Complete Exam Prep\project"
```

Create and activate a Python 3.11 virtual environment:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the project and test dependencies:

```powershell
python -m pip install -e ".[test]"
```

Create your local configuration file:

```powershell
Copy-Item .env.example .env
```

The `.env` file is local configuration. Do not commit a real API key.

## First run: CLI mode without Claude

CLI mode uses the deterministic local client by default. This is the easiest
way to understand the workflow and does not need `ANTHROPIC_API_KEY`.

Create a UTF-8 requirement file:

```powershell
@"
Verify that GET /users returns HTTP 200.
"@ | Set-Content -Encoding utf8 requirement.txt
```

Run the agent:

```powershell
qa-agent run --requirement .\requirement.txt
```

You can also run it without installing the console script:

```powershell
python -m qa_agent run --requirement .\requirement.txt
```

The command prints JSON containing a `run_id`, status, and report. A
read-only GET run can complete immediately.

## Run the local mock API

The mock API gives the agent safe endpoints to practice against. Start it in
one PowerShell window:

```powershell
python -m uvicorn mock_api.main:app --host 127.0.0.1 --port 8000
```

Available practice endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /users` | Returns a valid user list |
| `GET /validation-error` | Returns a structured 422 response |
| `GET /flaky` | Demonstrates temporary failure behavior |
| `GET /malformed` | Returns malformed response content |
| `POST /state-change` | Changes in-memory state and requires approval |

You can check the mock API directly:

```powershell
Invoke-WebRequest http://127.0.0.1:8000/users
```

## Test a state-changing request

Put this in `requirement.txt`:

```text
Create a state change with POST /state-change.
```

Run:

```powershell
qa-agent run --requirement .\requirement.txt
```

The run pauses with `awaiting_approval`. Copy the returned `run_id`, then
approve it explicitly:

```powershell
qa-agent resume --run-id <RUN_ID> --approval approve
```

Only `approve` or `approved` permits the state-changing call. Any other
approval value fails the run.

## Use FastAPI mode

FastAPI mode exposes run status and reports over HTTP. Start it in a second
PowerShell window:

```powershell
cd "C:\Users\USER\Desktop\Claude Certified Developer (CCDV-F) Complete Exam Prep\project"
.\.venv\Scripts\Activate.ps1
python -m uvicorn qa_agent.api:app --host 127.0.0.1 --port 8001
```

Open the interactive API documentation:

```text
http://127.0.0.1:8001/docs
```

Create a run:

```powershell
$body = @{ requirement = "Verify GET /users returns HTTP 200." } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8001/runs `
  -Method Post -ContentType "application/json" -Body $body
```

Get the status:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/runs/<RUN_ID>
```

Get the report:

```powershell
Invoke-RestMethod http://127.0.0.1:8001/runs/<RUN_ID>/report
```

Approve a paused run:

```powershell
$body = @{ approval = "approve" } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8001/runs/<RUN_ID>/approval `
  -Method Post -ContentType "application/json" -Body $body
```

## Configuration

Copy `.env.example` to `.env` and edit only the values you need:

| Variable | Meaning | Safe local value |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | Claude API key | Empty for local mode |
| `CLAUDE_MODEL` | Claude generation model | A model available to your account |
| `BASE_URL` | Trusted API origin | `http://127.0.0.1:8000` |
| `QA_AGENT_USE_CLAUDE` | Use Claude instead of local fallback | `false` |
| `QA_AGENT_RUNTIME_DIR` | Redacted checkpoint directory | `../runtime/.qa_agent_runs` |

Set `QA_AGENT_USE_CLAUDE=true` only after setting a valid
`ANTHROPIC_API_KEY`. The default `false` setting is intentional: it makes
local learning deterministic and avoids API costs.

## Where to learn the source code

Read the files in this order:

1. `qa_agent/schemas.py`  
   Learn how `TestCase`, `Assertion`, `TestResult`, and `TestReport` are
   validated.
2. `qa_agent/guards.py`  
   Learn how prompt-injection patterns, paths, origins, and secrets are
   handled.
3. `qa_agent/tools.py`  
   Learn how an HTTP request is constrained before it is sent.
4. `qa_agent/prompts.py`  
   Learn XML prompt boundaries and structured output instructions.
5. `qa_agent/claude_client.py`  
   Learn model calls, token usage, parsing, and failure analysis.
6. `qa_agent/graph.py`  
   Learn LangGraph nodes, approval pauses, retries, and final reports.
7. `qa_agent/api.py`  
   Learn how a workflow becomes REST endpoints.
8. `qa_agent/cli.py`  
   Learn how CLI commands call the application lifecycle.

For every implementation feature, look for the matching file in `tests/`.
The tests show the expected behavior with deterministic fixtures.

## Run the tests

From the `project` folder:

```powershell
python -m pytest -q
```

Expected result:

```text
76 passed
```

Check Python syntax:

```powershell
python -m compileall qa_agent mock_api
```

The tests use fake Claude responses and local HTTP fixtures. They do not
require a network connection or API key.

## Safety boundaries

- Only configured origins and allow-listed paths can be called.
- Unsupported HTTP methods are rejected.
- State-changing requests require explicit approval.
- Request budgets and retries are bounded.
- Prompt-injection patterns are rejected before Claude is called.
- Secret headers, response previews, and checkpoint values are redacted.
- The project does not execute arbitrary code.
- This is a learning project, not a general-purpose production crawler.

## Course mapping

| Course | Source to inspect | Topic |
| --- | --- | --- |
| 1 | `claude_client.py` | Messages API and credentials |
| 3 | `claude_client.py` | Model routing |
| 4 | `schemas.py`, `report.py` | Token usage and bounded output |
| 5 | `graph.py` | Retries and request budgets |
| 6 | `graph.py`, `api.py`, `cli.py` | Agents, workflows, and approval |
| 7 | `prompts.py`, `schemas.py` | XML and structured output |
| 8 | `tools.py` | Tool contracts and MCP-style boundaries |
| 9 | `guards.py`, `report.py` | Security and redaction |
| 10 | `mock_api/`, `tests/` | Evaluation and debugging |
| 11 | `tests/test_integration.py` | End-to-end exam-style verification |

## Troubleshooting

### `qa-agent` is not recognized

Use the module form:

```powershell
python -m qa_agent run --requirement .\requirement.txt
```

Or install the project again:

```powershell
python -m pip install -e ".[test]"
```

### `No module named uvicorn`

Activate the virtual environment and install the project:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

### The run cannot connect to `/users`

Confirm the mock API is running on port `8000`, and that `.env` contains:

```dotenv
BASE_URL=http://127.0.0.1:8000
```

### Claude is not being called

This is expected when `QA_AGENT_USE_CLAUDE=false`. Set it to `true` and
provide `ANTHROPIC_API_KEY` only when you want to use the real API.

## Additional documentation

The workspace-level `docs/` folder contains the design specification and
implementation plan. The workspace-level README explains the relationship
between the course folders and this project.
