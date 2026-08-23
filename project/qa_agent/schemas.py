from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class HttpMethod(str, Enum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class RiskLevel(str, Enum):
    READ_ONLY = "read_only"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AssertionKind(str, Enum):
    STATUS_CODE = "status_code"
    CONTENT_TYPE = "content_type"
    RESPONSE_SIZE = "response_size"
    JSON_PATH_EXISTS = "json_path_exists"
    JSON_VALUE = "json_value"
    HEADER_EQUALS = "header_equals"
    BODY_CONTAINS = "body_contains"


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class FailureCategory(str, Enum):
    ASSERTION = "assertion"
    TRANSPORT = "transport"
    TIMEOUT = "timeout"
    VALIDATION = "validation"
    SAFETY = "safety"
    UNKNOWN = "unknown"


class SchemaModel(BaseModel):
    # [第 7 課] 嚴格結構化輸出可拒絕模型未宣告的欄位。
    model_config = ConfigDict(extra="forbid")


class Assertion(SchemaModel):
    kind: AssertionKind
    expected: Any | None = None
    path: str | None = None

    @model_validator(mode="after")
    def validate_required_fields(self) -> "Assertion":
        if self.kind is AssertionKind.STATUS_CODE and self.expected is None:
            raise ValueError("status_code assertions require expected")
        if self.kind is AssertionKind.JSON_PATH_EXISTS and self.path is None:
            raise ValueError("json_path_exists assertions require path")
        return self


class TestCase(SchemaModel):
    id: str
    title: str
    method: HttpMethod
    path: str
    headers: dict[str, str] = Field(default_factory=dict)
    query: dict[str, str] = Field(default_factory=dict)
    body: Any | None = None
    assertions: list[Assertion] = Field(min_length=1)
    risk: RiskLevel = RiskLevel.READ_ONLY
    requires_approval: bool = False

    @field_validator("path")
    @classmethod
    def path_must_start_with_slash(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("path must begin with '/'")
        return value

    @model_validator(mode="after")
    def validate_mutation_approval(self) -> "TestCase":
        mutation_methods = {
            HttpMethod.POST,
            HttpMethod.PUT,
            HttpMethod.PATCH,
            HttpMethod.DELETE,
        }
        if self.method in mutation_methods and (
            self.risk is not RiskLevel.HIGH or not self.requires_approval
        ):
            raise ValueError(
                "Mutation methods require high risk and approval"
            )
        return self


class HttpResponseSummary(SchemaModel):
    status_code: int | None = None
    status_mismatch: bool | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    body_preview: str | None = None
    content_type: str | None = None
    response_size_bytes: int | None = Field(default=None, ge=0)
    elapsed_ms: float | None = None
    transport_error: str | None = None


class TestResult(SchemaModel):
    case_id: str
    passed: bool
    category: FailureCategory | None = None
    attempts: int = Field(default=1, ge=1)
    response: HttpResponseSummary | None = None
    assertion_failures: list[str] = Field(default_factory=list)
    analysis: str | None = None


class TokenUsage(SchemaModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)


class TestReport(SchemaModel):
    run_id: str
    status: RunStatus
    results: list[TestResult] = Field(default_factory=list)
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    errors: list[str] = Field(default_factory=list)


class FailureAnalysis(SchemaModel):
    """Structured explanation produced after a non-transient test failure."""

    category: FailureCategory
    root_cause: str
    recommendation: str
    is_transient: bool = False
    usage: TokenUsage = Field(default_factory=TokenUsage)
    stop_reason: str | None = None


class GeneratedCases(SchemaModel):
    """Cases plus the Messages API metadata needed for reporting."""

    test_cases: list[TestCase] = Field(default_factory=list)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    stop_reason: str | None = None
