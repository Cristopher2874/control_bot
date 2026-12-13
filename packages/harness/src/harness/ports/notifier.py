"""Puerto Notifier: que un módulo o un recordatorio me escriba, sin saber por qué canal."""

from typing import Protocol

from harness.kernel.module import Button


class Notifier(Protocol):
    def send(self, text: str, buttons: list[list[Button]] | None = None) -> None:
        """Envía un mensaje. No espera a que llegue: lo deja en camino y regresa."""
        ...
