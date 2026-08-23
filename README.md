# Anthropic Claude Certified Developer – Foundations (CCDV-F)

## Complete exam preparation workspace

This folder is your complete study workspace for the **Anthropic Claude
Certified Developer – Foundations (CCDV-F)** certificate exam. It contains:

1. The course lessons and practice exams.
2. A complete Claude QA Testing Agent project that demonstrates the course
   concepts in working Python code.
3. Design documents, tests, and local runtime files.

## Start here

If you are studying the course, begin with the numbered lesson folders:

```text
1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11
```

If you want to run or learn the software project, open:

```text
project/README.md
```

That README contains setup instructions, commands, API examples,
troubleshooting, and a source-code learning order.

## Workspace map

```text
Claude Certified Developer (CCDV-F) Complete Exam Prep/
│
├── 1 - Claude API Mechanics.../
├── 2 - Files API.../
├── 3 - Model Selection.../
├── 4 - Token Optimization.../
├── 5 - Agent Architecture.../
├── 6 - Workflows vs Agents.../
├── 7 - Prompt Engineering.../
├── 8 - Tool Design and MCP/
├── 9 - Security, Safety, and Guardrails/
├── 10 - Claude Code, Eval Design, and Debugging/
├── 11 - Full Exam Simulation.../
│
├── project/       Working Claude QA Testing Agent
├── docs/          Design specifications and implementation plans
├── runtime/       Generated caches and local run checkpoints
└── README.md      This workspace guide
```

## Course lessons

| Folder | What you learn |
| --- | --- |
| `1 - Claude API Mechanics Messages, Streaming, and Tool Use` | Messages API structure, roles, streaming, tool calls, and API request mechanics |
| `2 - Files API, Batch Processing, and Application Design Patterns` | Files API, batch requests, application patterns, and asynchronous processing |
| `3 - Model Selection Opus, Sonnet, Haiku Tradeoffs and Routing` | Model capability, cost/latency tradeoffs, and routing work to the right model |
| `4 - Token Optimization Caching, Batching, and Context Trimming` | Token usage, prompt caching, batching, context windows, and cost control |
| `5 - Agent Architecture Loops, Subagents, and Orchestration` | Agent loops, bounded retries, subagents, and orchestration patterns |
| `6 - Workflows vs Agents and Multi-Agent Design` | When to use workflows, agents, LangGraph, and multi-agent designs |
| `7 - Prompt Engineering XML Structure, Few-Shot, and Structured Output` | XML boundaries, few-shot examples, prompt structure, and validated output |
| `8 - Tool Design and Model Context Protocol (MCP)` | Tool schemas, safe tool execution, MCP concepts, and tool boundaries |
| `9 - Security, Safety, and Guardrails` | Prompt injection, SSRF, secret handling, least privilege, and safety controls |
| `10 - Claude Code, Eval Design, and Debugging` | Evaluation, regression testing, observability, debugging, and Claude Code |
| `11 - Full Exam Simulation and Test-Taking Strategy` | Full practice exams, timing, review strategy, and final preparation |

## Recommended study path

### Phase 1: Learn the fundamentals

Read lessons 1–4 first. Focus on:

- How Claude messages are structured.
- How tools are defined and called.
- How model choice affects cost and quality.
- How tokens and context affect application design.

### Phase 2: Learn application architecture

Read lessons 5–8. Focus on:

- The difference between a workflow and an autonomous agent.
- How to keep loops and retries bounded.
- How structured output becomes a Python data model.
- How tools should validate input before performing actions.

### Phase 3: Learn safety and evaluation

Read lessons 9–10. Focus on:

- Why prompt instructions alone are not a security boundary.
- How to protect secrets and prevent unsafe URLs.
- How to build repeatable evaluation tests.
- How to debug a failed Claude/tool interaction.

### Phase 4: Practice the exam

Use lesson 11 after completing the other lessons. Review every incorrect
answer and return to the related lesson rather than memorizing the answer.

## The Claude QA Testing Agent project

The `project/` folder is a practical example that combines the course topics.
It can:

- Accept an API testing requirement.
- Generate or load structured test cases.
- Validate methods, paths, assertions, and risk levels.
- Reject known prompt-injection patterns.
- Execute only allow-listed HTTP requests.
- Pause before state-changing requests.
- Retry selected transient failures within a bounded limit.
- Redact credentials from reports and checkpoints.
- Expose the workflow through a CLI and FastAPI.

Open the detailed project guide:

```text
project/README.md
```

Important project folders:

```text
project/qa_agent/
├── schemas.py          Pydantic models and enums
├── guards.py           Safety validation and redaction
├── tools.py            Safe HTTP execution
├── prompts.py          Claude prompt templates
├── claude_client.py    Anthropic API adapter
├── graph.py            LangGraph workflow
├── report.py           Report rendering
├── checkpoint_store.py Persistent local run state
├── cli.py              Command-line interface
└── api.py              FastAPI service

project/mock_api/       Safe local API target
project/tests/          Unit and integration tests
```

Recommended source-code learning order:

```text
schemas.py
  ↓
guards.py
  ↓
tools.py
  ↓
prompts.py
  ↓
claude_client.py
  ↓
graph.py
  ↓
api.py and cli.py
```

## Running the project tests

Open PowerShell and move into the project:

```powershell
cd "C:\Users\USER\Desktop\Claude Certified Developer (CCDV-F) Complete Exam Prep\project"
python -m pytest -q
```

The current test suite verifies schemas, safety guards, HTTP tools, Claude
client behavior, LangGraph execution, API routes, CLI behavior, checkpoint
handling, and end-to-end integration.

Expected result:

```text
76 passed
```

Check Python syntax:

```powershell
python -m compileall qa_agent mock_api
```

## Design documents

The `docs/` folder contains the planning history for the testing agent:

```text
docs/
└── superpowers/
    ├── specs/    Design and requirements
    └── plans/    Step-by-step implementation plan
```

Read these when you want to understand why the project was designed this
way, not only how the final code works.

## Runtime folder

The `runtime/` folder contains generated local files:

- `.pytest_cache/`: pytest's local cache.
- `.qa_agent_runs/`: redacted lifecycle checkpoints from local runs.

These files are not course content or source code. They can be ignored while
studying. Do not put API keys or other secrets in this folder.

## Safety reminder

The QA Testing Agent is a learning project. It is intentionally bounded:

- It does not crawl arbitrary websites.
- It does not execute arbitrary code.
- It does not allow arbitrary origins or paths.
- It requires explicit approval for state-changing requests.
- It uses a local deterministic client by default.

Use the included mock API for practice before connecting it to any real
service.
