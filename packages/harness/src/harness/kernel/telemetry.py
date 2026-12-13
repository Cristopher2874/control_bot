"""Trazas JSONL para entender qué pasó. Solo metadatos, nunca texto del usuario."""

import json
import logging
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Rescatadas de SensitiveDataFilter (legacy/app/utils/telemetry.py).
_SECRET_PATTERNS = [
    re.compile(r"\d{9,10}:[a-zA-Z0-9_-]{35}"),  # token de bot de Telegram
    re.compile(r"(?i)api_key[\s=:]+[a-zA-Z0-9_-]+"),
    re.compile(r"(?i)bearer[\s=:]+[a-zA-Z0-9_\-\.]+"),
    re.compile(r"(?i)secret[\s=:]+[a-zA-Z0-9_\-\.]+"),
]
REDACTED = "***REDACTED***"


def redact(text: str) -> str:
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list | tuple):
        return [_redact_value(v) for v in value]
    if isinstance(value, dict):
        return {k: _redact_value(v) for k, v in value.items()}
    return value


class Tracer:
    """``tracer("event_recorded", module="tracker")`` agrega una línea al JSONL del día.

    Nunca lanza: si la traza falla, el sistema sigue funcionando.
    """

    def __init__(self, traces_dir: Path, clock: Callable[[], datetime]) -> None:
        self._dir = traces_dir
        self._clock = clock

    def __call__(self, name: str, **meta: Any) -> None:
        now = self._clock()
        record = {"ts": now.isoformat(), "event": name, **_redact_value(meta)}
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            path = self._dir / f"{now.date().isoformat()}.jsonl"
            with path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        except OSError:
            logger.warning("No se pudo escribir la traza %s", name)
