"""A qué día pertenece cada momento y en qué estado está cada día."""

import json
import os
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Literal, cast
from zoneinfo import ZoneInfo

from harness.kernel.store import EventStore

DayState = Literal["open", "postponed", "closed"]
Clock = Callable[[], datetime]


class DayClosedError(Exception):
    """Se intentó registrar un evento en un día ya cerrado."""


class DayBook:
    """Sabe qué día es (con corte a ``day_starts_at``) y guarda el estado de cada día.

    El estado vive en ``state.json``; un día que no aparece ahí está ``open``.
    """

    def __init__(
        self,
        state_path: Path,
        tz: ZoneInfo,
        day_starts_at: time,
        store: EventStore,
        clock: Clock | None = None,
    ) -> None:
        self._state_path = state_path
        self._tz = tz
        self._shift = timedelta(hours=day_starts_at.hour, minutes=day_starts_at.minute)
        self._store = store
        self._clock = clock

    def now(self) -> datetime:
        return self._clock() if self._clock else datetime.now(self._tz)

    def day_for(self, ts: datetime) -> date:
        """Un mensaje a las 03:59 (con corte a las 04:00) cuenta para el día anterior."""
        if ts.tzinfo is None:
            raise ValueError("ts debe tener zona horaria")
        return (ts.astimezone(self._tz) - self._shift).date()

    def today(self) -> date:
        return self.day_for(self.now())

    def _load(self) -> dict[str, str]:
        if not self._state_path.exists():
            return {}
        with self._state_path.open(encoding="utf-8") as f:
            return json.load(f)

    def state(self, day: date) -> DayState:
        return cast(DayState, self._load().get(day.isoformat(), "open"))

    def set_state(self, day: date, state: DayState) -> None:
        data = self._load()
        if state == "open":
            data.pop(day.isoformat(), None)
        else:
            data[day.isoformat()] = state
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        # Escritura atómica: si algo falla a la mitad, el archivo viejo queda intacto.
        tmp = self._state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self._state_path)

    def unclosed_days(self) -> list[date]:
        """Días con eventos o pospuestos que no están cerrados, del más viejo al más nuevo."""
        data = self._load()
        days = set(self._store.days_with_events())
        days |= {date.fromisoformat(d) for d, s in data.items() if s == "postponed"}
        return sorted(d for d in days if data.get(d.isoformat()) != "closed")
