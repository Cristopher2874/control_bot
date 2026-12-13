"""Registro de eventos: un archivo JSONL por día, al que solo se le agregan líneas."""

import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from harness.kernel.events import Event

logger = logging.getLogger(__name__)


class EventStore(Protocol):
    def append(self, event: Event) -> None: ...
    def read_day(self, day: date) -> list[Event]: ...
    def read_range(self, start: date, end: date) -> dict[date, list[Event]]: ...
    def days_with_events(self) -> list[date]: ...


class JsonlEventStore:
    """Guarda cada evento como una línea en ``<days_dir>/AAAA-MM-DD.jsonl``."""

    def __init__(self, days_dir: Path) -> None:
        self._dir = days_dir

    def _path(self, day: date) -> Path:
        return self._dir / f"{day.isoformat()}.jsonl"

    def append(self, event: Event) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        with self._path(event.day).open("a", encoding="utf-8", newline="\n") as f:
            f.write(event.model_dump_json() + "\n")

    def read_day(self, day: date) -> list[Event]:
        path = self._path(day)
        if not path.exists():
            return []
        events: list[Event] = []
        with path.open(encoding="utf-8") as f:
            for number, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                try:
                    events.append(Event.model_validate_json(line))
                except ValidationError:
                    # Una línea a medio escribir (corte de luz) no debe tumbar el día entero.
                    logger.warning("Línea inválida en %s:%d, se omite", path.name, number)
        return events

    def read_range(self, start: date, end: date) -> dict[date, list[Event]]:
        result: dict[date, list[Event]] = {}
        day = start
        while day <= end:
            result[day] = self.read_day(day)
            day += timedelta(days=1)
        return result

    def days_with_events(self) -> list[date]:
        if not self._dir.exists():
            return []
        days: list[date] = []
        for path in self._dir.glob("*.jsonl"):
            try:
                days.append(date.fromisoformat(path.stem))
            except ValueError:
                continue
        return sorted(days)
