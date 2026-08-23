"""FastAPI service exposing QA run lifecycle endpoints."""

from __future__ import annotations

import os
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .claude_client import ClaudeClient
from .checkpoint_store import CheckpointStore
from .guards import redact_text, validate_requirement
from .graph import QAWorkflow
from .schemas import (
    Assertion,
    AssertionKind,
    FailureAnalysis,
    FailureCategory,
    GeneratedCases,
    HttpMethod,
    RiskLevel,
    RunStatus,
    TokenUsage,
)

app = FastAPI(title="Claude QA Test Agent")
BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8001")
ALLOWED_PATHS = ("/users", "/validation-error", "/flaky", "/malformed", "/state-change")
_runs: dict[str, dict[str, Any]] = {}
_workflows: dict[str, QAWorkflow] = {}
_checkpoint_store = CheckpointStore()


class RunRequest(BaseModel):
    requirement: str = Field(min_length=1)


class ApprovalRequest(BaseModel):
    approval: str


class LocalClaudeClient:
    """Deterministic fallback so the local service is usable without API credentials."""

    def generate_test_cases(self, requirement: str) -> GeneratedCases:
        mutation = "state-change" in requirement.lower() or "post" in requirement.lower()
        path = "/state-change" if mutation else "/users"
        method = HttpMethod.POST if mutation else HttpMethod.GET
        case = {
            "id": "local-1",
            "title": "Exercise requested endpoint",
            "method": method,
            "path": path,
            "assertions": [Assertion(kind=AssertionKind.STATUS_CODE, expected=200)],
            "risk": RiskLevel.HIGH if mutation else RiskLevel.READ_ONLY,
            "requires_approval": mutation,
        }
        from .schemas import TestCase
        return GeneratedCases(test_cases=[TestCase(**case)])

    def analyze_failure(self, case, result) -> FailureAnalysis:
        return FailureAnalysis(
            category=FailureCategory.UNKNOWN,
            root_cause="The endpoint could not be verified",
            recommendation="Check that the configured mock API is running",
            usage=TokenUsage(),
        )


def _workflow(run_id: str) -> QAWorkflow:
    # [第 6 課] The graph remains the execution boundary; the local client keeps
    # this service deterministic until an application explicitly opts into Claude.
    client: Any = LocalClaudeClient()
    if os.environ.get("QA_AGENT_USE_CLAUDE", "").lower() == "true":
        client = ClaudeClient()
    return QAWorkflow(
        client,
        trusted_base_url=BASE_URL,
        allowed_base_url=BASE_URL,
        allowed_paths=ALLOWED_PATHS,
        run_id=run_id,
    )


def _public_state(run_id: str, state: dict[str, Any]) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "status": state.get("status", RunStatus.PENDING).value
        if isinstance(state.get("status"), RunStatus)
        else state.get("status", RunStatus.PENDING),
        "approval_required": bool(state.get("approval_required", False)),
    }


def _restore_state(state: dict[str, Any]) -> dict[str, Any]:
    from .schemas import HttpResponseSummary, TestCase, TestResult

    restored = dict(state)
    if restored.get("status") is not None:
        restored["status"] = RunStatus(restored["status"])
    if restored.get("token_usage") is not None:
        restored["token_usage"] = TokenUsage.model_validate(restored["token_usage"])
    if restored.get("test_cases") is not None:
        restored["test_cases"] = [TestCase.model_validate(case) for case in restored["test_cases"]]
    if restored.get("results") is not None:
        restored["results"] = [TestResult.model_validate(result) for result in restored["results"]]
    if restored.get("current_result") is not None and isinstance(restored["current_result"], dict):
        restored["current_result"] = TestResult.model_validate(restored["current_result"])
    if restored.get("current_response") is not None and isinstance(restored["current_response"], dict):
        restored["current_response"] = HttpResponseSummary.model_validate(restored["current_response"])
    return restored


def _save_checkpoint(run_id: str, state: dict[str, Any]) -> None:
    _checkpoint_store.save(run_id, state)


@app.post("/runs", status_code=202)
async def create_run(payload: RunRequest) -> dict[str, Any]:
    try:
        requirement = validate_requirement(payload.requirement)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    run_id = str(uuid.uuid4())
    workflow = _workflow(run_id)
    state = await workflow.run(requirement)
    _workflows[run_id] = workflow
    stored_state = dict(state)
    # [第 9 課] Persist only validated, redacted requirement text in the API store.
    stored_state["requirement"] = redact_text(requirement)
    _runs[run_id] = stored_state
    _save_checkpoint(run_id, stored_state)
    result = _public_state(run_id, state)
    result["report"] = state.get("report")
    return result


@app.get("/runs/{run_id}")
async def get_run(run_id: str) -> dict[str, Any]:
    state = _runs.get(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="run not found")
    return _public_state(run_id, state)


@app.post("/runs/{run_id}/approval")
async def approve_run(run_id: str, payload: ApprovalRequest) -> dict[str, Any]:
    workflow = _workflows.get(run_id)
    if workflow is None:
        persisted = _checkpoint_store.load(run_id)
        if persisted is None:
            raise HTTPException(status_code=404, detail="run not found")
        workflow = _workflow(run_id)
        workflow.restore(_restore_state(persisted))
        _workflows[run_id] = workflow
    if payload.approval.lower() not in {"approve", "approved"}:
        state = await workflow.resume(False)
    else:
        state = await workflow.resume(True)
    stored_state = dict(state)
    stored_state["requirement"] = redact_text(str(stored_state.get("requirement", "")))
    _runs[run_id] = stored_state
    _save_checkpoint(run_id, stored_state)
    return _public_state(run_id, state) | {"report": state.get("report")}


@app.get("/runs/{run_id}/report")
async def get_report(run_id: str) -> dict[str, Any]:
    state = _runs.get(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail="run not found")
    report = state.get("report")
    if report is None:
        raise HTTPException(status_code=409, detail="report is not ready")
    return report


def reset_runs() -> None:
    """Clear local state for tests and development."""
    _runs.clear()
    _workflows.clear()
