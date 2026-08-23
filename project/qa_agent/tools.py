"""Bounded HTTP tools exposed to the QA agent."""

from __future__ import annotations

from typing import Any, Mapping
from urllib.parse import urlsplit

import httpx

from .guards import (
    RequestBudget,
    redact_headers,
    redact_text,
    requires_approval,
    validate_path,
)
from .schemas import HttpResponseSummary


async def execute_api_request(
    *,
    trusted_base_url: str,
    allowed_base_url: str,
    path: str,
    method: str,
    allowed_paths: list[str] | tuple[str, ...],
    headers: Mapping[str, str] | None = None,
    query: Mapping[str, str] | None = None,
    body: Any = None,
    expected_status: int | None = None,
    timeout: float = 10.0,
    max_response_preview: int = 2000,
    approval_granted: bool = False,
    budget: RequestBudget | None = None,
) -> HttpResponseSummary:
    """Execute one approved request against a fixed API origin."""
    if expected_status is not None and (
        isinstance(expected_status, bool)
        or not isinstance(expected_status, int)
        or not 100 <= expected_status <= 599
    ):
        raise ValueError("expected_status must be an integer from 100 to 599")
    normalized_method = method.upper()
    if normalized_method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
        raise ValueError("HTTP method is not allowed")
    if requires_approval(normalized_method) and not approval_granted:
        raise PermissionError("approval is required for state-changing requests")
    configured = urlsplit(allowed_base_url)
    requested = urlsplit(trusted_base_url)
    if (
        not configured.scheme
        or not configured.netloc
        or configured.query
        or configured.fragment
        or not requested.scheme
        or not requested.netloc
        or requested.query
        or requested.fragment
        or (requested.scheme.lower(), requested.netloc.lower())
        != (configured.scheme.lower(), configured.netloc.lower())
    ):
        raise ValueError("base URL is not the trusted configured origin")
    safe_path = validate_path(path, allowed_paths)
    request_budget = budget if budget is not None else RequestBudget(max_requests=1)
    request_budget.consume()

    # [第 9 課] Validate all inputs before sending; fixed origin and path prevent SSRF.
    url = trusted_base_url.rstrip("/") + safe_path
    request_headers = dict(headers or {})
    sensitive_headers = {
        "authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "proxy-authorization",
    }
    if any(header.lower() in sensitive_headers for header in request_headers):
        raise PermissionError("sensitive request headers are not allowed")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
            async with client.stream(
                normalized_method,
                url,
                headers=request_headers,
                params=query,
                json=body,
            ) as response:
                body = bytearray()
                response_size_bytes = 0
                async for chunk in response.aiter_bytes():
                    response_size_bytes += len(chunk)
                    remaining = max_response_preview - len(body)
                    if remaining > 0:
                        body.extend(chunk[:remaining])
    except httpx.RequestError:
        # [第 9 課] 不把內部例外細節回傳給模型或使用者。
        return HttpResponseSummary(
            status_code=None,
            status_mismatch=None,
            headers={},
            body_preview=None,
            transport_error="request failed",
        )

    # [第 9 課] Least privilege: read only the bounded preview, never the full response body.
    preview = redact_text(bytes(body).decode("utf-8", errors="replace")[:max_response_preview])
    return HttpResponseSummary(
        status_code=response.status_code,
        status_mismatch=(
            expected_status is not None and response.status_code != expected_status
        ),
        headers=redact_headers(dict(response.headers)),
        body_preview=preview,
        response_size_bytes=response_size_bytes,
        transport_error=None,
    )
