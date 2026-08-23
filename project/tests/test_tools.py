import pytest

import qa_agent.tools as tools
from qa_agent.schemas import HttpResponseSummary
from qa_agent.tools import execute_api_request


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_execute_api_request_uses_fixed_base_url_and_caps_preview(monkeypatch):
    class Response:
        status_code = 200
        headers = {"X-Secret": "value"}

        async def aclose(self):
            pass

        async def aiter_bytes(self):
            yield b"x" * 100

    class Stream:
        async def __aenter__(self):
            return Response()

        async def __aexit__(self, *args):
            pass

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def stream(self, method, url, **kwargs):
            assert method == "GET"
            assert url == "https://api.example.test/v1/users"
            return Stream()

    monkeypatch.setattr(tools.httpx, "AsyncClient", lambda **kwargs: Client())

    result = await execute_api_request(
        trusted_base_url="https://api.example.test",
        allowed_base_url="https://api.example.test",
        path="/v1/users",
        method="GET",
        allowed_paths=["/v1"],
        query={"active": "true"},
        body=None,
        expected_status=200,
        timeout=2,
        max_response_preview=20,
        budget=tools.RequestBudget(max_requests=1),
    )

    assert isinstance(result, HttpResponseSummary)
    assert result.status_code == 200
    assert len(result.body_preview) <= 20
    assert result.headers["X-Secret"] == "value"
    assert result.status_mismatch is False


@pytest.mark.anyio
async def test_execute_api_request_tracks_total_size_beyond_preview_cap(monkeypatch):
    class Response:
        status_code = 200
        headers = {}

        async def aiter_bytes(self):
            yield b"x" * 15
            yield b"y" * 25

    class Stream:
        async def __aenter__(self):
            return Response()

        async def __aexit__(self, *args):
            pass

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def stream(self, *args, **kwargs):
            return Stream()

    monkeypatch.setattr(tools.httpx, "AsyncClient", lambda **kwargs: Client())

    result = await execute_api_request(
        trusted_base_url="https://api.example.test",
        allowed_base_url="https://api.example.test",
        path="/v1/users",
        method="GET",
        allowed_paths=["/v1"],
        max_response_preview=20,
        budget=tools.RequestBudget(max_requests=1),
    )

    assert result.body_preview == "x" * 15 + "y" * 5
    assert result.response_size_bytes == 40


@pytest.mark.anyio
async def test_execute_api_request_rejects_sensitive_request_headers(monkeypatch):
    request_sent = False

    def unexpected_client(**kwargs):
        nonlocal request_sent
        request_sent = True
        raise AssertionError("request must not be sent")

    monkeypatch.setattr(tools.httpx, "AsyncClient", unexpected_client)

    with pytest.raises(PermissionError):
        await execute_api_request(
            trusted_base_url="https://api.example.test",
            allowed_base_url="https://api.example.test",
            path="/v1/users",
            method="GET",
            allowed_paths=["/v1"],
            headers={"Authorization": "Bearer secret"},
            budget=tools.RequestBudget(max_requests=1),
        )

    assert request_sent is False


@pytest.mark.anyio
async def test_execute_api_request_rejects_set_cookie_request_header_case_insensitively(
    monkeypatch,
):
    request_sent = False

    def unexpected_client(**kwargs):
        nonlocal request_sent
        request_sent = True
        raise AssertionError("request must not be sent")

    monkeypatch.setattr(tools.httpx, "AsyncClient", unexpected_client)

    with pytest.raises(PermissionError):
        await execute_api_request(
            trusted_base_url="https://api.example.test",
            allowed_base_url="https://api.example.test",
            path="/v1/users",
            method="GET",
            allowed_paths=["/v1"],
            headers={"sEt-CoOkIe": "session=secret"},
            budget=tools.RequestBudget(max_requests=1),
        )

    assert request_sent is False


@pytest.mark.anyio
async def test_execute_api_request_reports_expected_status_mismatch(monkeypatch):
    class Response:
        status_code = 404
        headers = {}

        async def aiter_bytes(self):
            if False:
                yield b""

    class Stream:
        async def __aenter__(self):
            return Response()

        async def __aexit__(self, *args):
            pass

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def stream(self, *args, **kwargs):
            return Stream()

    monkeypatch.setattr(tools.httpx, "AsyncClient", lambda **kwargs: Client())

    result = await execute_api_request(
        trusted_base_url="https://api.example.test",
        allowed_base_url="https://api.example.test",
        path="/v1/users",
        method="GET",
        allowed_paths=["/v1"],
        expected_status=200,
        budget=tools.RequestBudget(max_requests=1),
    )

    assert result.status_code == 404
    assert result.status_mismatch is True


@pytest.mark.anyio
@pytest.mark.parametrize("expected_status", [True, False, 99, 600, "200", 200.0])
async def test_execute_api_request_validates_expected_status(expected_status):
    with pytest.raises(ValueError):
        await execute_api_request(
            trusted_base_url="https://api.example.test",
            allowed_base_url="https://api.example.test",
            path="/v1/users",
            method="GET",
            allowed_paths=["/v1"],
            expected_status=expected_status,
        )


@pytest.mark.anyio
async def test_execute_api_request_requires_approval_for_mutations():
    with pytest.raises(PermissionError):
        await execute_api_request(
            trusted_base_url="https://api.example.test",
            allowed_base_url="https://api.example.test",
            path="/v1/users",
            method="POST",
            allowed_paths=["/v1"],
            budget=tools.RequestBudget(max_requests=1),
        )


@pytest.mark.anyio
async def test_execute_api_request_requires_trusted_base_url_and_budget():
    with pytest.raises(ValueError):
        await execute_api_request(
            trusted_base_url="https://evil.example.test",
            allowed_base_url="https://api.example.test",
            path="/v1/users",
            method="GET",
            allowed_paths=["/v1"],
        )
    with pytest.raises(ValueError):
        await execute_api_request(
            trusted_base_url="https://api.example.test",
            allowed_base_url="https://api.example.test",
            path="/v1/users",
            method="GET",
            allowed_paths=["/v1"],
            budget=tools.RequestBudget(max_requests=0),
        )


@pytest.mark.anyio
async def test_execute_api_request_returns_safe_transport_error(monkeypatch):
    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def stream(self, *args, **kwargs):
            raise tools.httpx.ConnectError("secret internal detail")

    monkeypatch.setattr(tools.httpx, "AsyncClient", lambda **kwargs: Client())

    result = await execute_api_request(
            trusted_base_url="https://api.example.test",
        allowed_base_url="https://api.example.test",
        path="/v1/users",
        method="GET",
        allowed_paths=["/v1"],
        budget=tools.RequestBudget(max_requests=1),
    )

    assert isinstance(result, HttpResponseSummary)
    assert result.status_code is None
    assert result.transport_error == "request failed"
