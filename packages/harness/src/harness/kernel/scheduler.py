"""Recordatorios a su hora. Sin dependencias: el canal llama a ``tick()`` cada 30 s.

``due_jobs`` es una función pura (fácil de probar). ``Scheduler`` le agrega memoria en
``.harness/scheduler.json`` para no repetir un recordatorio tras reiniciar el bot.
"""

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

# Si el bot arranca muy tarde, no se disparan de golpe los recordatorios de la mañana.
MAX_LATE = timedelta(hours=3)


@dataclass(frozen=True)
class Job:
    """Algo que corre una vez al día a la hora ``at`` (``weekdays``: 0 = lunes)."""

    name: str
    at: time
    run: Callable[[], None]
    weekdays: frozenset[int] | None = None


@dataclass(frozen=True)
class SchedulerState:
    last_runs: dict[str, date]
    snoozed: dict[str, datetime]


def due_jobs(jobs: list[Job], state: SchedulerState, now: datetime) -> list[Job]:
    """Los jobs que tocan ahora: ya pasó su hora hoy y no han corrido hoy, o vence su snooze."""
    due = []
    for job in jobs:
        snooze = state.snoozed.get(job.name)
        if snooze is not None and snooze <= now:
            due.append(job)
            continue
        if job.weekdays is not None and now.weekday() not in job.weekdays:
            continue
        if state.last_runs.get(job.name) == now.date():
            continue
        if now.time() >= job.at:
            due.append(job)
    return due


def _is_late(job: Job, now: datetime) -> bool:
    scheduled = datetime.combine(now.date(), job.at, tzinfo=now.tzinfo)
    return now - scheduled > MAX_LATE


class Scheduler:
    def __init__(
        self,
        jobs: list[Job],
        state_path: Path,
        clock: Callable[[], datetime],
        trace: Callable[..., None],
        enabled: Callable[[], bool] = lambda: True,
    ) -> None:
        self.jobs = jobs
        self.state_path = state_path
        self.clock = clock
        self.trace = trace
        self.enabled = enabled  # sin notifier (CLI) los jobs no corren

    # --- memoria --------------------------------------------------------------------

    def _load(self) -> SchedulerState:
        if not self.state_path.exists():
            return SchedulerState({}, {})
        data: dict[str, Any] = json.loads(self.state_path.read_text(encoding="utf-8"))
        return SchedulerState(
            {k: date.fromisoformat(v) for k, v in data.get("last_runs", {}).items()},
            {k: datetime.fromisoformat(v) for k, v in data.get("snoozed", {}).items()},
        )

    def _save(self, state: SchedulerState) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "last_runs": {k: v.isoformat() for k, v in state.last_runs.items()},
            "snoozed": {k: v.isoformat() for k, v in state.snoozed.items()},
        }
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, self.state_path)

    # --- uso ------------------------------------------------------------------------

    def tick(self) -> list[str]:
        """Corre lo que toca. Devuelve los nombres de los jobs que corrieron."""
        if not self.enabled():
            return []
        now = self.clock()
        state = self._load()
        ran: list[str] = []
        for job in due_jobs(self.jobs, state, now):
            snoozed = state.snoozed.pop(job.name, None) is not None
            state.last_runs[job.name] = now.date()
            if not snoozed and _is_late(job, now):
                self.trace("job_ran", job=job.name, result="skipped_late")
                continue
            try:
                job.run()
                self.trace("job_ran", job=job.name, result="ok")
                ran.append(job.name)
            except Exception as error:  # un job roto no detiene a los demás
                self.trace("job_ran", job=job.name, result=type(error).__name__)
        self._save(state)
        return ran

    def snooze(self, name: str, minutes: int) -> datetime:
        """Vuelve a correr ``name`` dentro de ``minutes`` (Remind me in 1h)."""
        state = self._load()
        until = self.clock() + timedelta(minutes=minutes)
        state.snoozed[name] = until
        self._save(state)
        return until

    def cancel_snooze(self, name: str) -> None:
        state = self._load()
        if state.snoozed.pop(name, None) is not None:
            self._save(state)

    def ran_today(self, name: str) -> bool:
        return self._load().last_runs.get(name) == self.clock().date()

    def mark_ran(self, name: str) -> None:
        """Da por hecho el job de hoy (por ejemplo, ya se ofreció cerrar al despertar)."""
        state = self._load()
        state.last_runs[name] = self.clock().date()
        self._save(state)
