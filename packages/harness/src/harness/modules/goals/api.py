"""Rutas web de goals, montadas en ``/api/goals`` (T11.1). Solo lectura."""

from typing import TYPE_CHECKING, Any

from fastapi import APIRouter

if TYPE_CHECKING:
    from harness.modules.goals.module import GoalsModule


def build_router(module: "GoalsModule") -> APIRouter:
    router = APIRouter()

    @router.get("/")
    def goals() -> list[dict[str, Any]]:
        return [
            {
                "id": g.id,
                "title": g.title,
                "status": g.status,
                "area": g.area,
                "target_date": g.target_date,
                "done": g.done,
                "total": g.total,
                "percent": g.percent,
            }
            for g in module.goals()
        ]

    return router
