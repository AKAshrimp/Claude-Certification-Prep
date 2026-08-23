"""Deterministic API QA workflow implemented with LangGraph."""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from typing import Any, Callable

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from .claude_client import ClaudeClient
from .guards import RequestBudget, validate_requirement
from .report import _safe_report
from .schemas import (
    AssertionKind,
    FailureCategory,
    HttpResponseSummary,
    RunStatus,
    TestReport,
    TestResult,
    TokenUsage,
)
from .state import QAState
from .tools import execute_api_request


def _add_usage(a: TokenUsage, b: TokenUsage) -> TokenUsage:
    return TokenUsage(
        input_tokens=a.input_tokens + b.input_tokens,
        output_tokens=a.output_tokens + b.output_tokens,
    )


def _json_path(value: Any, path: str) -> tuple[bool, Any]:
    path = path.removeprefix("$").lstrip(".")
    if not path:
        return True, value
    current = value
    for part in re.split(r"\.(?![^\[]*\])", path):
        for key, index in re.findall(r"^([^[\]]+)|\[([0-9]+)\]", part):
            if key:
                if not isinstance(current, dict) or key not in current:
                    return False, None
                current = current[key]
            else:
                if not isinstance(current, list) or int(index) >= len(current):
                    return False, None
                current = current[int(index)]
    return True, current


class QAWorkflow:
    """Owns a compiled graph and its local checkpoint store."""

    def __init__(
        self,
        claude: ClaudeClient,
        *,
        trusted_base_url: str,
        allowed_paths: tuple[str, ...] | list[str],
        allowed_base_url: str | None = None,
        max_requests: int = 20,
        run_id: str | None = None,
    ):
        self.claude = claude
        self.trusted_base_url = trusted_base_url
        self.allowed_base_url = allowed_base_url or trusted_base_url
        self.allowed_paths = tuple(allowed_paths)
        self.max_requests = max_requests
        self.run_id = run_id or str(uuid.uuid4())
        self._config = {"configurable": {"thread_id": self.run_id}}
        self._graph = self._build()

    def _build(self):
        builder = StateGraph(QAState)
        builder.add_node("validate_request", self.validate_request)
        builder.add_node("generate_test_cases", self.generate_test_cases)
        builder.add_node("select_next_case", self.select_next_case)
        builder.add_node("request_approval_if_needed", self.request_approval_if_needed)
        builder.add_node("execute_api_test", self.execute_api_test)
        builder.add_node("verify_result", self.verify_result)
        builder.add_node("analyze_failure", self.analyze_failure)
        builder.add_node("finalize_report", self.finalize_report)
        builder.add_edge(START, "validate_request")
        builder.add_edge("validate_request", "generate_test_cases")
        builder.add_edge("generate_test_cases", "select_next_case")
        builder.add_conditional_edges("select_next_case", self.route_case, {
            "approval": "request_approval_if_needed", "final": "finalize_report",
        })
        builder.add_conditional_edges("request_approval_if_needed", self.route_approval, {
            "execute": "execute_api_test", "pause": END,
        })
        builder.add_edge("execute_api_test", "verify_result")
        builder.add_conditional_edges("verify_result", self.route_verification, {
            "retry": "execute_api_test", "analyze": "analyze_failure", "next": "select_next_case",
            "budget": "finalize_report",
        })
        builder.add_edge("analyze_failure", "select_next_case")
        builder.add_edge("finalize_report", END)
        return builder.compile(checkpointer=InMemorySaver())

    async def validate_request(self, state: QAState) -> dict:
        return {"requirement": validate_requirement(state["requirement"]), "status": RunStatus.RUNNING}

    async def generate_test_cases(self, state: QAState) -> dict:
        generated = self.claude.generate_test_cases(state["requirement"])
        usage = _add_usage(state.get("token_usage", TokenUsage()), generated.usage)
        return {"test_cases": generated.test_cases, "token_usage": usage, "current_index": 0,
                "results": [], "retry_count": 0, "requests_used": 0}

    async def select_next_case(self, state: QAState) -> dict:
        index = state.get("current_index", 0)
        results = list(state.get("results", []))
        current = state.get("current_result")
        if current is not None and (not results or results[-1].case_id != current.case_id):
            results.append(current)
            index += 1
        if index >= len(state.get("test_cases", [])):
            return {"status": RunStatus.COMPLETED, "results": results, "current_index": index}
        return {"status": RunStatus.RUNNING, "retry_count": 0, "results": results,
                "current_index": index, "approval_required": False, "approval_granted": False,
                "budget_exhausted": False, "current_response": None, "current_result": None}

    async def request_approval_if_needed(self, state: QAState) -> dict:
        case = state["test_cases"][state["current_index"]]
        if case.requires_approval and not state.get("approval_granted", False):
            return {"status": RunStatus.AWAITING_APPROVAL, "approval_required": True}
        return {"status": RunStatus.RUNNING}

    async def execute_api_test(self, state: QAState) -> dict:
        case = state["test_cases"][state["current_index"]]
        if state.get("requests_used", 0) >= self.max_requests:
            return {"current_response": HttpResponseSummary(transport_error="request budget exhausted"),
                    "budget_exhausted": True, "status": RunStatus.FAILED,
                    "retry_count": state.get("retry_count", 0) + 1}
        try:
            response = await execute_api_request(
                trusted_base_url=self.trusted_base_url, allowed_base_url=self.allowed_base_url,
                path=case.path, method=case.method.value, allowed_paths=self.allowed_paths,
                headers=case.headers, query=case.query, body=case.body,
                approval_granted=state.get("approval_granted", False),
                budget=RequestBudget(self.max_requests, state.get("requests_used", 0)),
            )
        except Exception as exc:
            response = HttpResponseSummary(transport_error="request failed")
            errors = list(state.get("errors", [])) + [str(exc)]
        else:
            errors = state.get("errors", [])
        if response.content_type is None:
            response.content_type = next(
                (value for key, value in response.headers.items() if key.lower() == "content-type"),
                None,
            )
        if response.content_type:
            response.content_type = response.content_type.split(";", 1)[0].strip().lower()
        if response.response_size_bytes is None and response.body_preview is not None:
            response.response_size_bytes = len(response.body_preview.encode("utf-8"))
        return {"current_response": response, "requests_used": state.get("requests_used", 0) + 1,
                "errors": errors, "retry_count": state.get("retry_count", 0) + 1,
                "budget_exhausted": False}

    async def verify_result(self, state: QAState) -> dict:
        case = state["test_cases"][state["current_index"]]
        response: HttpResponseSummary = state["current_response"]
        failures: list[str] = []
        category = None
        if response.transport_error:
            category = FailureCategory.TRANSPORT
            failures.append(response.transport_error)
        try:
            body = json.loads(response.body_preview) if response.body_preview else None
        except (TypeError, json.JSONDecodeError):
            body = None
        for assertion in case.assertions:
            if assertion.kind is AssertionKind.STATUS_CODE and response.status_code != assertion.expected:
                failures.append(f"expected status {assertion.expected}, got {response.status_code}")
            elif assertion.kind is AssertionKind.CONTENT_TYPE:
                actual = response.content_type or next(
                    (value for key, value in response.headers.items() if key.lower() == "content-type"),
                    None,
                )
                if actual:
                    actual = actual.split(";", 1)[0].strip().lower()
                expected = str(assertion.expected).split(";", 1)[0].strip().lower()
                if actual != expected:
                    failures.append(f"expected content type {assertion.expected}, got {actual}")
            elif assertion.kind is AssertionKind.RESPONSE_SIZE:
                if response.response_size_bytes is None or response.response_size_bytes > assertion.expected:
                    failures.append(
                        f"response size exceeds {assertion.expected} bytes"
                    )
            elif assertion.kind is AssertionKind.JSON_PATH_EXISTS:
                exists, _ = _json_path(body, assertion.path or "")
                if not exists:
                    failures.append(f"missing JSON path {assertion.path}")
            elif assertion.kind is AssertionKind.JSON_VALUE:
                exists, actual = _json_path(body, assertion.path or "")
                if not exists or actual != assertion.expected:
                    failures.append(f"JSON value mismatch at {assertion.path}")
            elif assertion.kind is AssertionKind.HEADER_EQUALS:
                name = assertion.path or ""
                actual = next(
                    (value for key, value in response.headers.items() if key.lower() == name.lower()),
                    None,
                )
                if actual != assertion.expected:
                    failures.append(f"header mismatch: {name}")
            elif assertion.kind is AssertionKind.BODY_CONTAINS and (
                response.body_preview is None or str(assertion.expected) not in response.body_preview
            ):
                failures.append("body does not contain expected text")
        if failures and category is None:
            category = FailureCategory.ASSERTION
        result = TestResult(case_id=case.id, passed=not failures, category=category,
                            attempts=state.get("retry_count", 1), response=response,
                            assertion_failures=failures)
        updates: dict[str, Any] = {"current_result": result}
        if (
            state.get("requests_used", 0) >= self.max_requests
            and state.get("current_index", 0) + 1 < len(state.get("test_cases", []))
        ):
            updates.update({"status": RunStatus.FAILED, "budget_exhausted": True})
        return updates

    async def analyze_failure(self, state: QAState) -> dict:
        result = state["current_result"]
        analysis = self.claude.analyze_failure(state["test_cases"][state["current_index"]], result)
        result.analysis = f"{analysis.root_cause}: {analysis.recommendation}"
        result.category = analysis.category
        usage = _add_usage(state.get("token_usage", TokenUsage()), analysis.usage)
        return {"current_result": result, "token_usage": usage}

    async def finalize_report(self, state: QAState) -> dict:
        results = list(state.get("results", []))
        if state.get("current_result") is not None and (
            not results or results[-1].case_id != state["current_result"].case_id
        ):
            results.append(state["current_result"])
        report = TestReport(run_id=state.get("run_id", self.run_id), status=state.get("status", RunStatus.COMPLETED),
                            results=results, token_usage=state.get("token_usage", TokenUsage()),
                            errors=state.get("errors", []))
        return {"results": results, "report": _safe_report(report), "status": report.status}

    def route_case(self, state: QAState) -> str:
        return "final" if state.get("current_index", 0) >= len(state.get("test_cases", [])) else "approval"

    def route_approval(self, state: QAState) -> str:
        return "execute" if state.get("approval_granted", False) or not state.get("approval_required", False) else "pause"

    def route_verification(self, state: QAState) -> str:
        result: TestResult = state["current_result"]
        if state.get("budget_exhausted", False):
            return "budget"
        if result.passed:
            return "next"
        # [第 5 課] The retry edge is deliberately bounded to prevent runaway API cost.
        if result.category in {FailureCategory.TRANSPORT, FailureCategory.TIMEOUT} and state.get("retry_count", 1) <= 2:
            return "retry"
        return "analyze"

    async def run(self, requirement: str) -> QAState:
        initial: QAState = {"run_id": self.run_id, "requirement": requirement,
                            "status": RunStatus.PENDING, "token_usage": TokenUsage(),
                            "errors": [], "approval_granted": False}
        return await self._graph.ainvoke(initial, config=self._config)

    async def resume(self, approved: bool) -> QAState:
        # [第 6 課] Human approval is an explicit checkpoint, not an autonomous agent decision.
        state = dict(self._graph.get_state(self._config).values)
        if state.get("status") != RunStatus.AWAITING_APPROVAL:
            return state
        if not approved:
            state["status"] = RunStatus.FAILED
            self._graph.update_state(self._config, state, as_node="finalize_report")
            return await self._graph.ainvoke(None, config=self._config)
        # Updating the checkpoint as the approval node makes LangGraph continue
        # at its outgoing edge; generation and completed cases are untouched.
        self._graph.update_state(
            self._config,
            {"approval_granted": True, "status": RunStatus.RUNNING, "approval_required": False},
            as_node="request_approval_if_needed",
        )
        return await self._graph.ainvoke(None, config=self._config)

    def restore(self, state: QAState) -> None:
        """Seed a fresh in-memory graph from a persisted lifecycle checkpoint."""
        self._graph.update_state(self._config, state, as_node="request_approval_if_needed")


async def run_graph(requirement: str, claude: ClaudeClient, **kwargs) -> QAState:
    return await QAWorkflow(claude, **kwargs).run(requirement)
