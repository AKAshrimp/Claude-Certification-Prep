"""Small, redacted JSON checkpoints for CLI runs."""

# [第 6 課] Checkpoints make approval pauses resumable without losing workflow state.

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .guards import redact_text


def runtime_directory() -> Path:
    return Path(os.environ.get("QA_AGENT_RUNTIME_DIR", ".qa_agent_runs"))


def _safe(value: Any, *, key: str = "") -> Any:
    lowered = key.lower()
    if lowered in {"body", "body_preview"}:
        return "[REDACTED]" if value is not None else None
    if lowered in {"authorization", "cookie", "set-cookie", "x-api-key", "proxy-authorization"}:
        return "[REDACTED]"
    if (
        any(word in lowered for word in ("secret", "password", "api_key", "apikey"))
        or lowered == "token"
        or lowered.endswith("_token")
    ):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(k): _safe(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    if isinstance(value, str):
        value = redact_text(value)
        return re.sub(
            r"(?i)\b(?:token|password|secret|api[_-]?key)\s*[:=]\s*[^\s,;]+",
            lambda match: match.group(0).split("=" if "=" in match.group(0) else ":", 1)[0]
            + "=[REDACTED]",
            value,
        )
    if hasattr(value, "model_dump"):
        return _safe(value.model_dump(mode="json"), key=key)
    if hasattr(value, "value") and not isinstance(value, (str, bytes)):
        return value.value
    return value


class CheckpointStore:
    def __init__(self, directory: Path | str | None = None):
        self.directory = Path(directory) if directory is not None else runtime_directory()

    def path_for(self, run_id: str) -> Path:
        return self.directory / f"{run_id}.json"

    def save(self, run_id: str, state: dict[str, Any]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.path_for(run_id)
        path.write_text(json.dumps(_safe(state), ensure_ascii=False, indent=2), encoding="utf-8")

    def load(self, run_id: str) -> dict[str, Any] | None:
        path = self.path_for(run_id)
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
