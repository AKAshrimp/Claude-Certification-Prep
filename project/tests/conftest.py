import pytest

from mock_api.main import app, reset_state
from qa_agent.schemas import (
    Assertion,
    AssertionKind,
    GeneratedCases,
    HttpMethod,
    RiskLevel,
    TokenUsage,
    TestCase as Case,
)


class FakeClaude:
    """Deterministic Claude substitute for integration tests."""

    def __init__(self, cases: GeneratedCases):
        self.cases = cases
        self.generate_calls = 0
        self.analysis_calls = 0

    def generate_test_cases(self, requirement: str) -> GeneratedCases:
        self.generate_calls += 1
        return self.cases

    def analyze_failure(self, case, result):
        self.analysis_calls += 1
        from qa_agent.schemas import FailureAnalysis, FailureCategory

        return FailureAnalysis(
            category=FailureCategory.UNKNOWN,
            root_cause="deterministic fixture failure",
            recommendation="inspect the mock response",
        )


@pytest.fixture
def read_only_cases() -> GeneratedCases:
    return GeneratedCases(
        test_cases=[
            Case(
                id="GET-users-001",
                title="List users",
                method=HttpMethod.GET,
                path="/users",
                assertions=[
                    Assertion(kind=AssertionKind.STATUS_CODE, expected=200),
                ],
                risk=RiskLevel.READ_ONLY,
            )
        ],
        usage=TokenUsage(input_tokens=11, output_tokens=7),
        stop_reason="end_turn",
    )


@pytest.fixture
def fake_claude(read_only_cases):
    return FakeClaude(read_only_cases)


@pytest.fixture
def mock_api_app():
    reset_state()
    return app
