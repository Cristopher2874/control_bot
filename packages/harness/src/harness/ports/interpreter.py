"""Puerto Interpreter: texto libre a ``Intent`` (T10.2).

El kernel prueba una cadena de intérpretes en orden: las reglas y, si no entienden, un modelo.
"""

from datetime import date
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:  # solo para los tipos: el kernel importa este puerto
    from harness.kernel.module import Intent, IntentSpec


class InterpretError(Exception):
    """El intérprete falló o su salida no es válida. Se prueba el siguiente de la cadena."""


class Interpreter(Protocol):
    name: str  # para la telemetría

    def interpret(
        self, text: str, specs: "list[IntentSpec]", today: date
    ) -> "Intent | None":
        """``None`` si no entiende. Lanza ``InterpretError`` si falla."""
        ...
