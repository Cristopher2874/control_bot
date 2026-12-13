"""Puerto Assistant: mandarle un prompt armado por el kernel a un asistente (ADR-0009).

El kernel no sabe si detrás hay Claude Desktop por GUI, solo un archivo o algo futuro.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class AssistantResult:
    """``ok``: todo lo pedido salió bien. ``sent``: el prompt llegó, aunque no hubo respuesta."""

    ok: bool
    text: str | None = None
    error: str | None = None
    sent: bool = False
    attempts: int = 0  # intentos de copiar la respuesta (telemetría)


class Assistant(Protocol):
    name: str

    def send(self, prompt: str, expect_reply: bool = False) -> AssistantResult:
        """Envía el prompt. Sin ``expect_reply``, ``ok=True`` significa "enviado".

        Con ``expect_reply=True`` espera la respuesta y la devuelve en ``text``.
        Si se agota el tiempo: ``ok=False``, ``sent=True``, ``error="timeout"``.
        """
        ...
