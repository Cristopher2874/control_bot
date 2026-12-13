"""Llamar al Assistant con su traza. Nunca se registran el prompt ni la respuesta."""

import time

from harness.kernel.telemetry import Tracer
from harness.ports.assistant import Assistant, AssistantResult


def ask_assistant(
    assistant: Assistant, prompt: str, trace: Tracer, expect_reply: bool = True
) -> AssistantResult:
    started = time.monotonic()
    result = assistant.send(prompt, expect_reply=expect_reply)
    trace(
        "assistant_reply" if expect_reply else "assistant_sent",
        adapter=assistant.name,
        ok=result.ok,
        sent=result.sent,
        attempts=result.attempts,
        ms=round((time.monotonic() - started) * 1000),
    )
    return result
