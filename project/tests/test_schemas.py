import pytest
from pydantic import ValidationError

from qa_agent import schemas


def test_valid_case_accepts_enum_method_and_assertion():
    case = schemas.TestCase(
        id="GET-users-001",
        title="List users",
        method="GET",
        path="/users",
        assertions=[
            schemas.Assertion(kind="status_code", expected=200),
            schemas.Assertion(kind="json_path_exists", path="$.items"),
        ],
        risk="read_only",
        requires_approval=False,
    )

    assert case.method.value == "GET"
    assert case.assertions[0].kind.value == "status_code"


@pytest.mark.parametrize(
    ("method", "risk", "requires_approval"),
    [
        (method, "read_only", True)
        for method in ("POST", "PUT", "PATCH", "DELETE")
    ]
    + [
        (method, "high", False)
        for method in ("POST", "PUT", "PATCH", "DELETE")
    ],
)
def test_mutating_case_requires_approval_and_non_read_only_risk(
    method, risk, requires_approval
):
    with pytest.raises(ValidationError, match="Mutation"):
        schemas.TestCase(
            id=f"{method}-users-001",
            title="Create user",
            method=method,
            path="/users",
            assertions=[schemas.Assertion(kind="status_code", expected=201)],
            risk=risk,
            requires_approval=requires_approval,
        )


@pytest.mark.parametrize("risk", ["low", "medium"])
def test_mutating_case_rejects_low_and_medium_risk(risk):
    with pytest.raises(ValidationError, match="Mutation"):
        schemas.TestCase(
            id="POST-users-001",
            title="Create user",
            method="POST",
            path="/users",
            assertions=[schemas.Assertion(kind="status_code", expected=201)],
            risk=risk,
            requires_approval=True,
        )


def test_mutating_case_accepts_approval_and_non_read_only_risk():
    case = schemas.TestCase(
        id="PATCH-users-001",
        title="Update user",
        method="PATCH",
        path="/users/1",
        assertions=[schemas.Assertion(kind="status_code", expected=200)],
        risk="high",
        requires_approval=True,
    )

    assert case.method is schemas.HttpMethod.PATCH


def test_status_code_assertion_requires_expected():
    with pytest.raises(ValidationError):
        schemas.Assertion(kind="status_code")


def test_json_path_exists_assertion_requires_path():
    with pytest.raises(ValidationError):
        schemas.Assertion(kind="json_path_exists")


def test_case_rejects_unknown_fields_and_missing_assertions():
    with pytest.raises(ValidationError):
        schemas.TestCase(
            id="bad",
            title="Bad",
            method="TRACE",
            path="/users",
            assertions=[],
            unexpected="value",
        )


def test_case_requires_absolute_api_path():
    with pytest.raises(ValidationError):
        schemas.TestCase(
            id="bad-path",
            title="Bad path",
            method="GET",
            path="users",
            assertions=[schemas.Assertion(kind="status_code", expected=200)],
        )


def test_report_contains_result_and_token_usage():
    report = schemas.TestReport(
        run_id="run-1",
        status="completed",
        results=[],
        token_usage=schemas.TokenUsage(input_tokens=2, output_tokens=3),
    )

    assert report.token_usage.output_tokens == 3


def test_models_forbid_extra_fields():
    with pytest.raises(ValidationError):
        schemas.Assertion(kind="status_code", expected=200, extra_field=True)

    with pytest.raises(ValidationError):
        schemas.HttpResponseSummary(status_code=200, unexpected="value")
