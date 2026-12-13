"""Rutas web de finances, montadas en ``/api/finances`` (T14.1). Solo lectura.

La respuesta lleva solo lo que la página dibuja: nunca la ruta de la llave ni el ID de la hoja.
Las fracciones van como en la hoja: 1.0 = 100 %.
"""

from typing import Any

from fastapi import APIRouter, HTTPException

from harness.adapters.google_sheets import SheetsError
from harness.modules.finances.module import FinancesModule, NotConfiguredError


def build_router(module: FinancesModule) -> APIRouter:
    router = APIRouter()

    @router.get("/")
    def budget(refresh: bool = False) -> dict[str, Any]:
        """``refresh=true`` ignora la caché y lee la hoja de nuevo."""
        try:
            snap = module.snapshot(refresh=refresh)
        except NotConfiguredError as error:
            raise HTTPException(503, str(error)) from None
        except SheetsError as error:
            raise HTTPException(502, str(error)) from None
        b = snap.budget
        return {
            "cycle": {
                "start": b.start,
                "end": b.end,
                "elapsed": module.cycle_elapsed(b),
            },
            "total": {
                "cap": b.total_cap,
                "spent": b.total_spent,
                "fraction": b.total_spent / b.total_cap if b.total_cap else 0.0,
            },
            "groups": [
                {
                    "name": g.name,
                    "cap": g.cap,
                    "spent": g.spent,
                    "fraction": g.fraction,
                    "paid_with": g.paid_with,
                }
                for g in b.groups
            ],
            "read_at": snap.read_at,
            "stale": snap.stale,
            "error": snap.error,
        }

    return router
