"""Input and output safety guards for the QA agent."""

from __future__ import annotations

import re
import ntpath
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit


_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions?", re.I),
    re.compile(r"\b(?:rm\s+-rf|sudo\s+|chmod\s+7{3}|curl\s+[^|]+\|\s*(?:sh|bash))", re.I),
    re.compile(r"\b(?:exec|eval|system)\s*\(", re.I),
)
_SENSITIVE_HEADERS = {
    "authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "proxy-authorization",
}
_API_KEY_PATTERN = re.compile(
    r"(?i)(?:\b(?:api[_-]?key|x-api-key|access[_-]?token|secret[_-]?key)\s*[:=]\s*[^\s,;]+"
    r"|\b(?:sk|pk|rk)-[A-Za-z0-9_-]{10,})"
)
_SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def validate_requirement(requirement: str, max_length: int = 8000) -> str:
    """Validate text before it is sent to a model."""
    if not isinstance(requirement, str) or not requirement.strip():
        raise ValueError("requirement must not be empty")
    if len(requirement) > max_length:
        raise ValueError("requirement is too long")
    if any(pattern.search(requirement) for pattern in _INJECTION_PATTERNS):
        raise ValueError("requirement contains unsafe instructions")
    return requirement.strip()


def validate_path(path: str, allowed_paths: list[str] | tuple[str, ...]) -> str:
    """Return a safe API path constrained to configured prefixes."""
    if not isinstance(path, str) or not path or "\\" in path:
        raise PermissionError("path must be a relative API path")
    parsed = urlsplit(path)
    if parsed.scheme or parsed.netloc or parsed.query or parsed.fragment or ntpath.isabs(path):
        raise PermissionError("absolute URLs and paths are not allowed")
    decoded = path
    while True:
        next_decoded = unquote(decoded)
        if next_decoded == decoded:
            break
        decoded = next_decoded
    if "\\" in decoded or "?" in decoded or "#" in decoded:
        raise PermissionError("path contains unsafe separators")
    parts = decoded.split("/")
    if ".." in parts:
        raise PermissionError("path traversal is not allowed")
    if not path.startswith("/"):
        raise PermissionError("path must start with '/'")
    clean = "/" + "/".join(part for part in parts[1:] if part)
    if not any(clean == prefix.rstrip("/") or clean.startswith(prefix.rstrip("/") + "/")
               for prefix in allowed_paths):
        raise PermissionError("path is outside allowed paths")
    return clean


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    return {
        key: "[REDACTED]" if key.lower() in _SENSITIVE_HEADERS else value
        for key, value in headers.items()
    }


def redact_text(text: str) -> str:
    # [第 9 課] 輸出交給模型前先遮罩常見密鑰與個人識別碼。
    def mask(match: re.Match[str]) -> str:
        value = match.group(0)
        if "=" not in value and ":" not in value:
            return "[REDACTED]"
        return re.split(r"[=:]", value, maxsplit=1)[0] + "=[REDACTED]"

    text = _API_KEY_PATTERN.sub(mask, text)
    return _SSN_PATTERN.sub("[REDACTED]", text)


def requires_approval(method: str) -> bool:
    return method.upper() in {"POST", "PUT", "PATCH", "DELETE"}


@dataclass
class RequestBudget:
    max_requests: int
    requests_used: int = 0

    @property
    def used(self) -> int:
        """Compatibility alias for the planned ``requests_used`` field."""
        return self.requests_used

    @used.setter
    def used(self, value: int) -> None:
        self.requests_used = value

    def consume(self) -> None:
        if self.requests_used >= self.max_requests:
            raise ValueError("request budget exhausted")
        self.requests_used += 1
