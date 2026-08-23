import json

import pytest

from qa_agent.graph import QAWorkflow
from qa_agent.report import render_json_report, render_markdown_report
from qa_agent.schemas import (
    Assertion,
    AssertionKind,
    GeneratedCases,
    HttpMethod,
    RiskLevel,
    TestCase,
    TokenUsage,
)


class FakeClaude:
    def __init__(self, cases):
        self.cases = cases
        self.generated = 0
        self.analyzed = 0

    def generate_test_cases(self, requirement):
        self.generated += 1
        return GeneratedCases(test_cases=self.cases, usage=TokenUsage(input_tokens=2, output_tokens=3))

    def analyze_failure(self, case, result):
        self.analyzed += 1
        from qa_agent.schemas import FailureAnalysis, FailureCategory
        return FailureAnalysis(
            category=FailureCategory.ASSERTION,
            root_cause="unexpected response",
            recommendation="investigate the API",
            usage=TokenUsage(input_tokens=5, output_tokens=7),
        )


def case(case_id="users", method=HttpMethod.GET, path="/users", expected=200, **kwargs):
    return TestCase(
        id=case_id, title=case_id, method=method, path=path,
        assertions=[Assertion(kind=AssertionKind.STATUS_CODE, expected=expected)],
        risk=kwargs.get("risk", RiskLevel.READ_ONLY),
        requires_approval=kwargs.get("requires_approval", False),
    )


@pytest.mark.asyncio
async def test_read_only_case_completes_and_verifies_status(monkeypatch):
    async def request(**kwargs):
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(status_code=200, status_mismatch=False, body_preview='{"ok":true}')

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    workflow = QAWorkflow(FakeClaude([case()]), trusted_base_url="http://testserver", allowed_paths=("/users",))
    state = await workflow.run("Check GET /users")
    assert state["status"] == "completed"
    assert state["results"][0].passed is True


@pytest.mark.asyncio
async def test_assertion_failure_is_not_retried(monkeypatch):
    async def request(**kwargs):
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(status_code=500, status_mismatch=True)

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    workflow = QAWorkflow(FakeClaude([case(expected=200)]), trusted_base_url="http://testserver", allowed_paths=("/users",))
    state = await workflow.run("Expect incorrect status")
    assert state["results"][0].attempts == 1
    assert state["results"][0].category.value == "assertion"
    assert state["token_usage"].input_tokens == 7
    assert state["token_usage"].output_tokens == 10


@pytest.mark.asyncio
async def test_transient_failure_retries_at_most_twice(monkeypatch):
    attempts = 0

    async def request(**kwargs):
        nonlocal attempts
        attempts += 1
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(transport_error="request failed")

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    workflow = QAWorkflow(FakeClaude([case()]), trusted_base_url="http://testserver", allowed_paths=("/users",))
    state = await workflow.run("Retry a flaky request")
    assert attempts == 3
    assert state["results"][0].attempts == 3


@pytest.mark.asyncio
async def test_request_budget_terminates_run(monkeypatch):
    calls = 0

    async def request(**kwargs):
        nonlocal calls
        calls += 1
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(status_code=500)

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    workflow = QAWorkflow(FakeClaude([case("one"), case("two")]), trusted_base_url="http://testserver",
                          allowed_paths=("/users",), max_requests=1)
    state = await workflow.run("Bound requests")
    assert calls == 1
    assert state["status"] == "failed"
    assert state["results"][0].passed is False


@pytest.mark.asyncio
async def test_protocol_and_business_json_path_assertions(monkeypatch):
    async def request(**kwargs):
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(
            status_code=200, headers={"Content-Type": "application/json"},
            body_preview='{"items":[{"id":42}]}',
        )

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    protocol_case = TestCase(
        id="protocol", title="protocol", method=HttpMethod.GET, path="/users",
        assertions=[
            Assertion(kind=AssertionKind.STATUS_CODE, expected=200),
            Assertion(kind=AssertionKind.CONTENT_TYPE, expected="application/json"),
            Assertion(kind=AssertionKind.RESPONSE_SIZE, expected=100),
            Assertion(kind=AssertionKind.JSON_VALUE, path="$.items[0].id", expected=42),
        ],
    )
    workflow = QAWorkflow(FakeClaude([protocol_case]), trusted_base_url="http://testserver",
                          allowed_paths=("/users",))
    state = await workflow.run("Verify response contract")
    assert state["results"][0].passed is True
    assert state["results"][0].response.content_type == "application/json"
    assert state["results"][0].response.response_size_bytes > 0


@pytest.mark.asyncio
async def test_header_assertion_matches_header_name_case_insensitively(monkeypatch):
    async def request(**kwargs):
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(headers={"X-Request-ID": "abc123"})

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    header_case = TestCase(
        id="header", title="header", method=HttpMethod.GET, path="/users",
        assertions=[Assertion(kind=AssertionKind.HEADER_EQUALS, path="x-request-id", expected="abc123")],
    )
    workflow = QAWorkflow(FakeClaude([header_case]), trusted_base_url="http://testserver",
                          allowed_paths=("/users",))
    state = await workflow.run("Verify response header")
    assert state["results"][0].passed is True


@pytest.mark.asyncio
async def test_state_change_pauses_then_resumes(monkeypatch):
    calls = []

    async def request(**kwargs):
        calls.append(kwargs["approval_granted"])
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(status_code=201, status_mismatch=False)

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    mutation = case("create", HttpMethod.POST, "/users", 201, risk=RiskLevel.HIGH, requires_approval=True)
    workflow = QAWorkflow(FakeClaude([mutation]), trusted_base_url="http://testserver", allowed_paths=("/users",))
    paused = await workflow.run("Create a user")
    assert paused["status"] == "awaiting_approval"
    assert calls == []
    resumed = await workflow.resume(approved=True)
    assert resumed["status"] == "completed"
    assert calls == [True]


@pytest.mark.asyncio
async def test_resume_preserves_generation_and_completes_multiple_cases(monkeypatch):
    calls = []

    async def request(**kwargs):
        calls.append(kwargs["approval_granted"])
        from qa_agent.schemas import HttpResponseSummary
        return HttpResponseSummary(status_code=201 if kwargs["path"] == "/create" else 200)

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    mutation = case("create", HttpMethod.POST, "/create", 201, risk=RiskLevel.HIGH, requires_approval=True)
    read = case("read", HttpMethod.GET, "/users", 200)
    claude = FakeClaude([mutation, read])
    workflow = QAWorkflow(claude, trusted_base_url="http://testserver", allowed_paths=("/create", "/users"))
    paused = await workflow.run("Create then read")
    resumed = await workflow.resume(approved=True)
    assert resumed["status"] == "completed"
    assert claude.generated == 1
    assert [result.case_id for result in resumed["results"]] == ["create", "read"]
    assert calls == [True, False]


@pytest.mark.asyncio
async def test_rejected_approval_fails_without_executing(monkeypatch):
    calls = 0

    async def request(**kwargs):
        nonlocal calls
        calls += 1
        raise AssertionError("request must not execute")

    monkeypatch.setattr("qa_agent.graph.execute_api_request", request)
    mutation = case("create", HttpMethod.POST, "/users", 201, risk=RiskLevel.HIGH, requires_approval=True)
    workflow = QAWorkflow(FakeClaude([mutation]), trusted_base_url="http://testserver", allowed_paths=("/users",))
    await workflow.run("Create a user")
    rejected = await workflow.resume(approved=False)
    assert rejected["status"] == "failed"
    assert calls == 0


def test_reports_are_json_safe_and_redacted():
    from qa_agent.schemas import RunStatus, TestReport, TestResult, HttpResponseSummary
    report = TestReport(
        run_id="r1", status=RunStatus.COMPLETED,
        results=[TestResult(case_id="x", passed=True, response=HttpResponseSummary(
            status_code=200, headers={"Authorization": "[REDACTED]"}, body_preview="ok"))],
        token_usage=TokenUsage(output_tokens=3),
    )
    rendered = render_json_report(report)
    assert json.loads(rendered)["results"][0]["response"]["headers"]["Authorization"] == "[REDACTED]"
    markdown = render_markdown_report(report)
    assert "x" in markdown and "3" in markdown
