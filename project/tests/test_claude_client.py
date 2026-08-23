import json

import pytest

from qa_agent.claude_client import (
    ClaudeClient,
    ModelOutputError,
    parse_generated_cases,
)
from qa_agent.schemas import TestCase, TestResult


class FakeResponse:
    def __init__(self, text, input_tokens=0, output_tokens=0, stop_reason="end_turn"):
        self.content = [type("Block", (), {"text": text})()]
        self.usage = type(
            "Usage", (), {"input_tokens": input_tokens, "output_tokens": output_tokens}
        )()
        self.stop_reason = stop_reason


def test_parse_cases_from_response():
    response = FakeResponse(
        '{"test_cases": [{"id":"GET-users-001","title":"List users",'
        '"method":"GET","path":"/users","assertions":'
        '[{"kind":"status_code","expected":200}],'
        '"risk":"read_only","requires_approval":false}]}',
        input_tokens=11,
        output_tokens=22,
    )
    result = parse_generated_cases(response)
    assert result.test_cases[0].path == "/users"
    assert result.usage.input_tokens == 11
    assert result.usage.output_tokens == 22
    assert result.stop_reason == "end_turn"


def test_malformed_model_output_has_controlled_error():
    with pytest.raises(ModelOutputError, match="valid JSON"):
        parse_generated_cases(FakeResponse("not json"))


def test_client_routes_models_and_sends_explicit_messages():
    class Messages:
        def __init__(self):
            self.calls = []

        def create(self, **kwargs):
            self.calls.append(kwargs)
            return FakeResponse('{"test_cases": []}')

    class FakeAnthropic:
        def __init__(self):
            self.messages = Messages()

    sdk = FakeAnthropic()
    client = ClaudeClient(api_key="test-only", anthropic_client=sdk)
    requirement = "Check <GET /users> & confirm \"safe\""
    client.generate_test_cases(requirement)
    call = sdk.messages.calls[0]
    assert call["model"] == client.generation_model
    assert call["max_tokens"] == client.generation_max_tokens
    assert call["system"]
    assert call["messages"] == [
        {
            "role": "user",
            "content": (
                "<requirement>Check &lt;GET /users&gt; &amp; confirm "
                '"safe"</requirement>'
            ),
        }
    ]


def test_client_can_select_generation_model_from_environment(monkeypatch):
    monkeypatch.setenv("CLAUDE_MODEL", "claude-test-model")
    client = ClaudeClient(anthropic_client=type("SDK", (), {})())
    assert client.generation_model == "claude-test-model"


def test_failure_analysis_returns_schema():
    class Messages:
        def __init__(self):
            self.calls = []

        def create(self, **kwargs):
            self.calls.append(kwargs)
            return FakeResponse(
                json.dumps(
                    {
                        "category": "assertion",
                        "root_cause": "Expected status differs",
                        "recommendation": "Check the endpoint contract",
                        "is_transient": False,
                    }
                ),
                input_tokens=13,
                output_tokens=7,
                stop_reason="end_turn",
            )

    messages = Messages()
    case = TestCase(
        id="x<&",
        title="title <unsafe>",
        method="GET",
        path="/x?value=a&b=1",
        assertions=[{"kind": "status_code", "expected": 200}],
    )
    result = TestResult(
        case_id="x<&",
        passed=False,
        assertion_failures=["status <mismatch>"],
        analysis="body contains a & b",
    )
    client = ClaudeClient(
        api_key="test-only",
        anthropic_client=type("SDK", (), {"messages": messages})(),
    )
    analysis = client.analyze_failure(case, result)
    assert analysis.category == "assertion"
    assert analysis.is_transient is False
    assert analysis.usage.input_tokens == 13
    assert analysis.usage.output_tokens == 7
    assert analysis.stop_reason == "end_turn"
    call = messages.calls[0]
    assert call["model"] == client.analysis_model
    assert call["max_tokens"] == client.analysis_max_tokens
    content = call["messages"][0]["content"]
    assert content.startswith("<test_case>\n")
    assert content.endswith("\n</response_summary>")
    assert '"id":"x&lt;&amp;"' in content
    assert '"title":"title &lt;unsafe&gt;"' in content
    assert '"path":"/x?value=a&amp;b=1"' in content
    assert '"assertion_failures":["status &lt;mismatch&gt;"]' in content
    assert '"analysis":"body contains a &amp; b"' in content
    assert "<mismatch>" not in content


def test_stream_text_wraps_and_escapes_prompt():
    class Messages:
        def __init__(self):
            self.calls = []

        def stream(self, **kwargs):
            self.calls.append(kwargs)

            class Stream:
                def __enter__(self):
                    return iter([])

                def __exit__(self, *args):
                    return False

            return Stream()

    messages = Messages()
    sdk = type("SDK", (), {"messages": messages})()
    client = ClaudeClient(api_key="test-only", anthropic_client=sdk)
    list(client.stream_text("Prompt <tag> & 'quoted'"))
    call = messages.calls[0]
    assert call["messages"] == [
        {
            "role": "user",
            "content": "<prompt>Prompt &lt;tag&gt; &amp; 'quoted'</prompt>",
        }
    ]


def test_stream_text_yields_text_deltas():
    class Messages:
        def stream(self, **kwargs):
            class Stream:
                def __enter__(self):
                    return iter(
                        [
                            type("Event", (), {"type": "content_block_delta", "delta": type("D", (), {"text": "a"})()})(),
                            type("Event", (), {"type": "content_block_delta", "delta": type("D", (), {"text": "b"})()})(),
                        ]
                    )

                def __exit__(self, *args):
                    return False

            return Stream()

    sdk = type("SDK", (), {"messages": Messages()})()
    assert list(ClaudeClient(api_key="test-only", anthropic_client=sdk).stream_text("hello")) == ["a", "b"]
