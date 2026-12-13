"""El kernel: carga los módulos activos, guarda eventos y reparte mensajes y eventos.

No conoce ningún módulo concreto: recibe un registro ``{nombre: clase}`` y crea los que
lista ``modules:`` en ``config/app.yaml``. ``build_kernel`` es el composition root, el único
lugar que junta el kernel con el registro real de módulos.
"""

import time
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from harness.config import Settings
from harness.kernel.bus import EventBus
from harness.kernel.closing import DayCloser
from harness.kernel.config import AppConfig, load_app_config
from harness.kernel.day_guard import DayGuard
from harness.kernel.days import DayBook, DayClosedError
from harness.kernel.events import Event
from harness.kernel.module import Command, Ctx, Intent, Module, Reply
from harness.kernel.scheduler import Job, Scheduler
from harness.kernel.store import EventStore, JsonlEventStore
from harness.kernel.telemetry import Tracer
from harness.ports.assistant import Assistant
from harness.ports.interpreter import Interpreter, InterpretError

Registry = Mapping[str, type[Module]]

# El kernel aporta el botón de cierre como un pseudo-módulo llamado "day".
CLOSE_COMMAND = Command("close", "🌙 Close day", "day")


class UnknownModuleError(ValueError):
    """``modules:`` nombra un módulo que no está en el registro."""


class ModuleNotActiveError(LookupError):
    """Un intent apunta a un módulo que no está activo."""


class Kernel:
    def __init__(
        self,
        config: AppConfig,
        store: EventStore,
        days: DayBook,
        tracer: Tracer,
        registry: Registry,
    ) -> None:
        self.config = config
        self.store = store
        self.days = days
        self.trace = tracer
        self.bus = EventBus(on_error=self._on_handler_error)
        self.ctx = Ctx(store=store, days=days, config=config, record=self.record, trace=tracer)
        self.closer: DayCloser | None = None  # lo conecta from_config si hay Assistant
        self.scheduler: Scheduler | None = None  # lo conecta from_config
        self.guard = DayGuard(self)
        self.modules: dict[str, Module] = {}
        for name in config.modules:
            cls = registry.get(name)
            if cls is None:
                disponibles = ", ".join(sorted(registry)) or "(ninguno)"
                raise UnknownModuleError(f"Módulo '{name}' no existe. Disponibles: {disponibles}")
            module = cls(self.ctx, config.module_config.get(name, {}))
            self.modules[name] = module
            self.bus.subscribe(name, module.on_event)
        self.bus.subscribe("day", self.guard.on_event)
        # Import tardío: adapters importa al kernel. build_kernel pone la cadena de la config.
        from harness.adapters.rules_interpreter import RulesInterpreter

        self.interpreters: list[Interpreter] = [RulesInterpreter(self.modules)]
        tracer("kernel_started", modules=list(self.modules))

    @classmethod
    def from_config(
        cls,
        config_dir: Path,
        registry: Registry,
        data_dir: Path | None = None,
        clock: Callable[[], datetime] | None = None,
        assistant: Assistant | None = None,
    ) -> "Kernel":
        config = load_app_config(config_dir / "app.yaml")
        data_dir = data_dir or config.data_dir
        store = JsonlEventStore(data_dir / "days")
        days = DayBook(
            data_dir / "days" / "state.json", config.tz, config.day_starts_at, store, clock
        )
        tracer = Tracer(data_dir / "traces", clock=days.now)
        kernel = cls(config, store, days, tracer, registry)
        if assistant is not None:
            kernel.ctx.assistant = assistant
            kernel.closer = DayCloser(
                kernel, assistant, config_dir / "prompts" / "close_day.md", data_dir / "outbox",
                vault_dir=config.vault_dir,
            )
        kernel.scheduler = Scheduler(
            kernel.jobs(),
            data_dir / "scheduler.json",
            clock=days.now,
            trace=tracer,
            enabled=lambda: kernel.ctx.notifier is not None,
        )
        return kernel

    def _on_handler_error(self, module: str, error: Exception) -> None:
        self.trace("event_handler_failed", module=module, error=type(error).__name__)

    def record(self, event: Event) -> Event:
        """Guarda el evento y lo reparte a todos los módulos. Un día cerrado lo rechaza."""
        if self.days.state(event.day) == "closed":
            raise DayClosedError(f"El día {event.day} ya está cerrado")
        self.store.append(event)
        self.trace(
            "event_recorded",
            module=event.module,
            kind=event.kind,
            key=event.key,
            source=event.source,
        )
        self.bus.publish(event)
        return event

    def dispatch(self, intent: Intent) -> Reply | None:
        if intent.module == CLOSE_COMMAND.module:
            if intent.action == "close" and self.closer is not None:
                return self.closer.step(intent.day).reply
            return self.guard.handle(intent)
        module = self.modules.get(intent.module)
        if module is None:
            raise ModuleNotActiveError(f"El módulo '{intent.module}' no está activo")
        return module.handle(intent)

    def interpret(self, text: str) -> Intent | None:
        """Recorre la cadena de intérpretes; el primero que entienda gana."""
        specs = [spec for module in self.modules.values() for spec in module.intents()]
        today = self.days.today()
        for interpreter in self.interpreters:
            started = time.perf_counter()
            intent: Intent | None = None
            try:
                intent = interpreter.interpret(text, specs, today)
                outcome = "ok" if intent is not None else "none"
            except InterpretError:
                outcome = "invalid"
            self.trace(  # nunca el texto
                "interpret_result",
                interpreter=interpreter.name,
                outcome=outcome,
                module=intent.module if intent is not None else None,
                ms=round((time.perf_counter() - started) * 1000),
            )
            if intent is not None:
                return intent
        return None

    def jobs(self) -> list[Job]:
        return [j for m in self.modules.values() for j in m.jobs()] + self.guard.jobs()

    def commands(self) -> list[Command]:
        commands = [c for module in self.modules.values() for c in module.commands()]
        return commands + [CLOSE_COMMAND] if self.closer is not None else commands


def build_kernel(settings: Settings | None = None) -> Kernel:
    """Composition root: arma el kernel real con la config del repo y los módulos disponibles."""
    # Imports tardíos: el kernel no depende de los módulos ni de los adaptadores concretos.
    from harness.adapters import build_assistant, build_interpreters
    from harness.modules import AVAILABLE

    settings = settings or Settings()
    config = load_app_config(settings.config_dir / "app.yaml")
    kernel = Kernel.from_config(
        settings.config_dir, registry=AVAILABLE, assistant=build_assistant(config)
    )
    kernel.interpreters = build_interpreters(config, settings, kernel.modules)
    return kernel
