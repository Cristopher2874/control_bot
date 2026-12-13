"""Puerto Assistant: mandarle un prompt armado por el kernel a un asistente (ADR-0009).

El kernel no sabe si detrás hay Claude Desktop por GUI, solo un archivo o algo futuro.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AssistantResult:
    ok: bool
    text: str | None = None
    error: str | None = None


class Assistant(Protocol):
    name: str

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        """Envía el prompt. ``ok=True`` sin respuesta significa "enviado".

        ``expect_reply=True`` (leer la respuesta) llega en T12.1.
        """
        ...
