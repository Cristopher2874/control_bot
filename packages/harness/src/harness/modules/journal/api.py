"""Rutas web del journal, montadas en ``/api/journal`` (T9.1).

La validación vive en ``JournalModule.log``, la misma que usa Telegram.
"""

from datetime import date
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from harness.kernel.events import Value
from harness.kernel.module import Intent
from harness.modules.journal.module import KEYS

if TYPE_CHECKING:
    from harness.modules.journal.module import JournalModule


class LogIn(BaseModel):
    key: str
    value: Value = None
    note: str | None = None
    day: date | None = None


def build_router(module: "JournalModule") -> APIRouter:
    router = APIRouter()
    days = module.ctx.days
    tz = module.ctx.config.tz

    @router.get("/day")
    def day_entries(day: date | None = None) -> dict[str, Any]:
        day = day or days.today()
        entries: dict[str, list[dict[str, Any]]] = {key: [] for key in KEYS}
        for e in module.events(day):
            entries[e.key].append({
                "id": e.id,
                "time": e.ts.astimezone(tz).strftime("%H:%M"),
                "value": e.value,
                "note": e.note,
                "source": e.source,
            })
        return {"day": day, "state": days.state(day), "entries": entries}

    @router.post("/log")
    def log(body: LogIn) -> dict[str, Any]:
        intent = Intent(module.name, "log", key=body.key, value=body.value, note=body.note,
                        source="web", day=body.day)
        try:
            event = module.log(intent)  # DayClosedError → 409 (lo traduce la app web)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {"event": event.model_dump(mode="json")}

    return router
