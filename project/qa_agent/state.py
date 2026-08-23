from typing import Any, TypedDict

from .schemas import RunStatus, TestCase, TestResult, TokenUsage


# [第 6 課] Typed state is the shared contract between graph nodes.
class QAState(TypedDict, total=False):
    """State shared by the QA graph nodes."""

    requirement: str
    test_cases: list[TestCase]
    current_index: int
    results: list[TestResult]
    retry_count: int
    approval_required: bool
    status: RunStatus
    errors: list[str]
    token_usage: TokenUsage
    run_id: str
    approval_granted: bool
    current_response: Any
    current_result: TestResult
    requests_used: int
    report: dict[str, Any]
    budget_exhausted: bool
