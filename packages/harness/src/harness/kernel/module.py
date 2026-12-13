"""El contrato de un módulo y los tipos que intercambia con el kernel.

Un módulo es un flujo enchufable (tracker, journal, goals...). Implementa solo los métodos
que necesita: todos tienen una versión por defecto que no hace nada.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, ClassVar, Literal

from harness.kernel.config import AppConfig
from harness.kernel.days import DayBook
from harness.kernel.events import Event, Kind, Source, Value
from harness.kernel.scheduler import Job
from harness.kernel.store import EventStore
from harness.kernel.telemetry import Tracer

MAX_BUTTON_DATA_BYTES = 64  # límite de Telegram para callback_data


@dataclass(frozen=True)
class Button:
    """Botón inline. ``data`` tiene el formato ``module:action:key:value``."""

    label: str
    data: str

    def __post_init__(self) -> None:
        if len(self.data.encode("utf-8")) > MAX_BUTTON_DATA_BYTES:
            raise ValueError(f"data del botón supera {MAX_BUTTON_DATA_BYTES} bytes: {self.data!r}")


@dataclass(frozen=True)
class Command:
    """Un botón del teclado o un /comando que aporta un módulo."""

    name: str
    label: str
    module: str


@dataclass(frozen=True)
class Intent:
    """Lo que el usuario quiere hacer, venga de un botón, una regla o un modelo.

    ``source`` dice por dónde llegó (cli, telegram, web) y ``ts`` cuándo lo mandó el usuario
    (por ejemplo, la fecha del mensaje de Telegram). Ambos se copian al evento que se guarde.
    """

    module: str
    action: str
    key: str | None = None
    value: Value = None
    note: str | None = None
    source: Source = "system"
    ts: datetime | None = None
    day: date | None = None  # forzar el día (al cerrar un día anterior); si no, sale de ts


@dataclass(frozen=True)
class IntentSpec:
    """Algo que un módulo entiende, descrito para que un modelo pueda producirlo."""

    module: str
    action: str
    keys: tuple[str, ...]
    value: Literal["bool", "int1_5", "none"]
    description: str  # en inglés: va en el prompt
    needs_note: bool = False  # sin nota no hay nada que guardar


@dataclass(frozen=True)
class Reply:
    """Respuesta al usuario. ``awaiting``: el siguiente texto completa ese intent como nota."""

    text: str
    buttons: list[list[Button]] = field(default_factory=list)
    awaiting: Intent | None = None


@dataclass(frozen=True)
class CloseContribution:
    """Lo que un módulo aporta al cierre del día."""

    questions: list[Reply] = field(default_factory=list)
    digest: str = ""
    frontmatter: dict[str, Any] = field(default_factory=dict)


@dataclass
class Ctx:
    """Lo que el kernel le presta a cada módulo.

    ``notifier`` llega con Telegram (T7.1); ``assistant``, si el kernel tiene uno (T12.1).
    """

    store: EventStore
    days: DayBook
    config: AppConfig
    record: Callable[[Event], Event]
    trace: Tracer
    notifier: Any = None
    assistant: Any = None

    def now(self) -> datetime:
        return self.days.now()

    def day_for(self, ts: datetime) -> date:
        return self.days.day_for(ts)

    def event(
        self,
        module: str,
        kind: Kind,
        key: str,
        value: Value = None,
        note: str | None = None,
        source: Source = "system",
        ts: datetime | None = None,
        day: date | None = None,
    ) -> Event:
        """Arma un evento con su día ya calculado. No lo guarda: para eso está ``record``.

        ``day`` fuerza el día (por ejemplo, al responder el cierre de ayer).
        """
        ts = ts or self.now()
        return Event(
            ts=ts,
            day=day or self.day_for(ts),
            module=module,
            kind=kind,
            key=key,
            value=value,
            note=note,
            source=source,
        )


class Module:
    """Clase base de todos los módulos. Sobrescribe solo lo que uses."""

    name: ClassVar[str] = ""
    label: ClassVar[str] = ""

    def __init__(self, ctx: Ctx, config: dict[str, Any]) -> None:
        self.ctx = ctx
        self.config = config

    def commands(self) -> list[Command]:
        """Botones y /comandos que aporta a Telegram."""
        return []

    def parse(self, text: str) -> Intent | None:
        """Reglas deterministas para entender texto libre."""
        return None

    def intents(self) -> list[IntentSpec]:
        """Lo que un intérprete con modelo puede pedirle a este módulo (T10.2)."""
        return []

    def handle(self, intent: Intent) -> Reply | None:
        """Atiende un intent dirigido a este módulo."""
        return None

    def on_event(self, event: Event) -> None:
        """Se entera de cada evento guardado, de cualquier módulo."""

    def router(self) -> Any:
        """Rutas FastAPI que se montan en /api/<name> (T9.1). ``None`` si no tiene."""
        return None

    def jobs(self) -> list[Job]:
        """Recordatorios a su hora. Corren solo si hay notifier (Telegram)."""
        return []

    def weekly_review(self, start: date, end: date) -> str:
        """Su sección de la revisión del domingo. Vacía si no aporta nada."""
        return ""

    def close_day(self, day: date) -> CloseContribution:
        """Preguntas pendientes, resumen y frontmatter para el cierre del día."""
        return CloseContribution()
