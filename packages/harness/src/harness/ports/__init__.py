"""Puertos: interfaces de lo que el sistema necesita, sin atarse a quién lo hace."""

from harness.ports.assistant import Assistant, AssistantResult
from harness.ports.interpreter import Interpreter, InterpretError
from harness.ports.notifier import Notifier
from harness.ports.transcriber import Transcriber, TranscriptionError

__all__ = [
    "Assistant",
    "AssistantResult",
    "InterpretError",
    "Interpreter",
    "Notifier",
    "Transcriber",
    "TranscriptionError",
]
