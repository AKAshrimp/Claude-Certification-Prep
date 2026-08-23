"""Small, testable adapter around the Anthropic Messages API."""

import json
import os
from collections.abc import Iterator
from typing import Any
from xml.sax.saxutils import escape

from pydantic import ValidationError

from .prompts import FAILURE_ANALYSIS_SYSTEM_PROMPT, TEST_CASE_SYSTEM_PROMPT
from .schemas import FailureAnalysis, GeneratedCases, TestCase, TestResult, TokenUsage


class ModelOutputError(ValueError):
    """Raised when Claude does not return the required structured output."""


def _text(response: Any) -> str:
    parts = [getattr(block, "text", "") for block in getattr(response, "content", [])]
    return "".join(part for part in parts if part)


def _parse_json(response: Any) -> dict[str, Any]:
    raw = _text(response).strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:].lstrip()
    try:
        value = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ModelOutputError("Model output must be valid JSON") from exc
    if not isinstance(value, dict):
        raise ModelOutputError("Model output must be a JSON object")
    return value


def _usage(response: Any) -> TokenUsage:
    usage = getattr(response, "usage", None)
    return TokenUsage(
        input_tokens=getattr(usage, "input_tokens", 0),
        output_tokens=getattr(usage, "output_tokens", 0),
    )


def parse_generated_cases(response: Any) -> GeneratedCases:
    try:
        payload = _parse_json(response)
        return GeneratedCases(
            **payload, usage=_usage(response), stop_reason=getattr(response, "stop_reason", None)
        )
    except (ValidationError, TypeError, ValueError) as exc:
        if isinstance(exc, ModelOutputError):
            raise
        raise ModelOutputError("Model output does not match the test-case schema") from exc


class ClaudeClient:
    # [第 3 課] Route inexpensive generation to Haiku and diagnosis to Sonnet.
    generation_model = "claude-3-5-haiku-latest"
    analysis_model = "claude-3-5-sonnet-latest"
    generation_max_tokens = 4096
    analysis_max_tokens = 2048

    def __init__(
        self,
        api_key: str | None = None,
        *,
        anthropic_client: Any | None = None,
        generation_model: str | None = None,
        analysis_model: str | None = None,
    ) -> None:
        self.generation_model = (
            generation_model or os.environ.get("CLAUDE_MODEL") or self.generation_model
        )
        self.analysis_model = analysis_model or self.analysis_model
        # [第 1 課] Keep credentials inside the SDK client; never log or echo them.
        if anthropic_client is not None:
            self._client = anthropic_client
        else:
            try:
                import anthropic
            except ImportError as exc:
                raise RuntimeError(
                    "The anthropic package is required when no client is injected"
                ) from exc
            self._client = anthropic.Anthropic(
                api_key=api_key or os.environ.get("ANTHROPIC_API_KEY")
            )

    def generate_test_cases(self, requirement: str) -> GeneratedCases:
        requirement_content = f"<requirement>{escape(requirement)}</requirement>"
        response = self._client.messages.create(
            model=self.generation_model,
            max_tokens=self.generation_max_tokens,
            system=TEST_CASE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": requirement_content}],
        )
        return parse_generated_cases(response)

    def analyze_failure(self, case: TestCase, result: TestResult) -> FailureAnalysis:
        content = (
            "<test_case>\n"
            + escape(case.model_dump_json())
            + "\n</test_case>\n<response_summary>\n"
            + escape(result.model_dump_json())
            + "\n</response_summary>"
        )
        response = self._client.messages.create(
            model=self.analysis_model,
            max_tokens=self.analysis_max_tokens,
            system=FAILURE_ANALYSIS_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}],
        )
        try:
            return FailureAnalysis(
                **_parse_json(response),
                usage=_usage(response),
                stop_reason=getattr(response, "stop_reason", None),
            )
        except (ValidationError, TypeError, ValueError) as exc:
            if isinstance(exc, ModelOutputError):
                raise
            raise ModelOutputError("Model output does not match failure-analysis schema") from exc

    def stream_text(self, prompt: str) -> Iterator[str]:
        # [第 1 課] Streaming yields deltas without buffering the full response.
        prompt_content = f"<prompt>{escape(prompt)}</prompt>"
        with self._client.messages.stream(
            model=self.generation_model,
            max_tokens=self.generation_max_tokens,
            system=TEST_CASE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt_content}],
        ) as stream:
            for event in stream:
                if getattr(event, "type", None) == "content_block_delta":
                    text = getattr(getattr(event, "delta", None), "text", None)
                    if text:
                        yield text
