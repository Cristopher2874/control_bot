"""Kernel del centro de mando: módulos enchufables, eventos, días y bus."""

from harness.kernel.app import Kernel, ModuleNotActiveError, UnknownModuleError, build_kernel
from harness.kernel.bus import EventBus
from harness.kernel.config import AppConfig, load_app_config
from harness.kernel.days import DayBook, DayClosedError, DayState
from harness.kernel.events import Event, Kind, Source, Value
from harness.kernel.module import (
    Button,
    CloseContribution,
    Command,
    Ctx,
    Intent,
    IntentSpec,
    Module,
    Reply,
)
from harness.kernel.store import EventStore, JsonlEventStore
from harness.kernel.telemetry import Tracer, redact

__all__ = [
    "AppConfig",
    "Button",
    "CloseContribution",
    "Command",
    "Ctx",
    "DayBook",
    "DayClosedError",
    "DayState",
    "Event",
    "EventBus",
    "EventStore",
    "Intent",
    "IntentSpec",
    "JsonlEventStore",
    "Kernel",
    "Kind",
    "Module",
    "ModuleNotActiveError",
    "Reply",
    "Source",
    "Tracer",
    "UnknownModuleError",
    "Value",
    "build_kernel",
    "load_app_config",
    "redact",
]
