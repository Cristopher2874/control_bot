"""Rutas web del tracker, montadas en ``/api/tracker`` (T9.1).

Solo traducen HTTP a llamadas del módulo: la validación vive en ``TrackerModule.check``,
la misma que usa Telegram.
"""

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from harness.kernel.module import Intent

if TYPE_CHECKING:
    from harness.modules.tracker.module import TrackerModule

MAX_HEATMAP_DAYS = 53 * 7  # un año en la grilla del front (T9.2)


class CheckIn(BaseModel):
    key: str
    value: bool
    note: str | None = None
    day: date | None = None


def build_router(module: "TrackerModule") -> APIRouter:
    router = APIRouter()
    days = module.ctx.days

    @router.get("/today")
    def today(day: date | None = None) -> dict[str, Any]:
        day = day or days.today()
        done, total = module.score(day)
        habits = [
            {
                "key": s.habit.key,
                "label": s.habit.label,
                "state": s.state,
                "note": s.note,
                "auto": s.habit.is_auto,
                "streak": module.streak(s.habit, day),
            }
            for s in module.status(day)
        ]
        return {"day": day, "state": days.state(day), "done": done, "total": total,
                "habits": habits}

    @router.get("/heatmap")
    def heatmap(start: date | None = None, end: date | None = None) -> list[dict[str, Any]]:
        end = end or days.today()
        start = start or end - timedelta(days=89)
        span = (end - start).days + 1
        if not 1 <= span <= MAX_HEATMAP_DAYS:
            raise HTTPException(400, f"Range must be 1 to {MAX_HEATMAP_DAYS} days.")
        result = []
        for i in range(span):
            day = start + timedelta(days=i)
            done, total = module.score(day)
            ratio = round(done / total, 2) if total else 0.0
            result.append({"day": day, "done": done, "total": total, "ratio": ratio})
        return result

    @router.post("/check")
    def check(body: CheckIn) -> dict[str, Any]:
        intent = Intent(module.name, "check", key=body.key, value=body.value, note=body.note,
                        source="web", day=body.day)
        try:
            event = module.check(intent)  # DayClosedError → 409 (lo traduce la app web)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        done, total = module.score(event.day)
        return {"event": event.model_dump(mode="json"), "done": done, "total": total}

    return router
