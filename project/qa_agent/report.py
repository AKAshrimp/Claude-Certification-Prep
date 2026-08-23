"""Safe report serializers for completed QA runs."""

from __future__ import annotations

import json

from .guards import redact_headers, redact_text
from .schemas import TestReport


# [第 9 課] Reports are deep-copied and redacted before leaving the workflow.
def _safe_report(report: TestReport) -> dict:
    value = report.model_copy(deep=True)
    for result in value.results:
        if result.response is not None:
            result.response.headers = redact_headers(result.response.headers)
            if result.response.body_preview is not None:
                result.response.body_preview = redact_text(result.response.body_preview)
            if result.response.content_type is not None:
                result.response.content_type = redact_text(result.response.content_type)
            if result.response.transport_error is not None:
                result.response.transport_error = redact_text(result.response.transport_error)
        if result.analysis is not None:
            result.analysis = redact_text(result.analysis)
    value.errors = [redact_text(error) for error in value.errors]
    return value.model_dump(mode="json")


def render_json_report(report: TestReport) -> str:
    """Return only schema-backed, redacted JSON."""
    return json.dumps(_safe_report(report), ensure_ascii=False, sort_keys=True)


def render_markdown_report(report: TestReport) -> str:
    data = _safe_report(report)
    lines = [
        f"# QA report `{data['run_id']}`",
        "",
        f"Status: **{data['status']}**",
        f"Token usage: {data['token_usage']['input_tokens']} input, "
        f"{data['token_usage']['output_tokens']} output",
        "",
        "## Results",
    ]
    for result in data["results"]:
        category = result["category"] or "none"
        lines.append(
            f"- `{result['case_id']}`: {'PASS' if result['passed'] else 'FAIL'}; "
            f"category `{category}`; attempts `{result['attempts']}`"
        )
    return "\n".join(lines) + "\n"
