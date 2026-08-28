"""Shared adapter-facing redaction helpers."""

from __future__ import annotations

import os


def safe_message(value: Exception | str) -> str:
    """Return a useful error message with the active DeepXiv token redacted."""

    message = value if isinstance(value, str) else (str(value) or value.__class__.__name__)
    token = os.environ.get("DEEPXIV_TOKEN")
    if token:
        message = message.replace(token, "[REDACTED]")
    return message
