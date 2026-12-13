"""Módulo finances (T14.1): el presupuesto del ciclo, leído de Google Sheets.

Solo para la web local: no aporta botones a Telegram ni guarda eventos. La hoja hace todas
las cuentas; aquí solo se guarda la última lectura en memoria (nunca en disco) y se calcula
cuánto del ciclo ha pasado.
"""

import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from harness.adapters.google_sheets import Budget, GoogleSheetsReader, SheetsError
from harness.kernel.module import Ctx, Module

CACHE_TTL = timedelta(minutes=10)


class BudgetSource(Protocol):
    def read_budget(self) -> Budget: ...


class NotConfiguredError(RuntimeError):
    """Faltan la llave o el ID de la hoja en ``.env``."""


@dataclass(frozen=True)
class Snapshot:
    budget: Budget
    read_at: datetime
    stale: bool = False  # True: la hoja no respondió y esta es la última lectura buena
    error: str | None = None


class FinancesModule(Module):
    name = "finances"
    label = "finances"

    def __init__(self, ctx: Ctx, config: dict[str, Any]) -> None:
        super().__init__(ctx, config)
        key_file = str(config.get("key_file") or "").strip()
        sheet = str(config.get("sheet") or "").strip()
        # Los tests ponen aquí un lector falso.
        self.source: BudgetSource | None = (
            GoogleSheetsReader(Path(key_file), sheet) if key_file and sheet else None
        )
        self._cache: Snapshot | None = None
        self._lock = threading.Lock()  # dos pestañas abiertas no leen la hoja dos veces

    def snapshot(self, refresh: bool = False) -> Snapshot:
        """La lectura en caché si tiene menos de 10 min; si no (o con ``refresh``), una nueva.

        Si la hoja falla y hay una lectura anterior, la devuelve marcada como antigua.
        Sin lectura anterior, el error sube (``SheetsError``).
        """
        if self.source is None:
            raise NotConfiguredError(
                "Finances not configured: set HARNESS_GOOGLE_SHEETS_KEY and "
                "HARNESS_GOOGLE_SHEETS_ID in .env."
            )
        with self._lock:
            now = self.ctx.now()
            cached = self._cache
            if not refresh and cached and now - cached.read_at < CACHE_TTL:
                return cached
            started = time.perf_counter()
            try:
                budget = self.source.read_budget()
            except SheetsError as error:
                self._trace(started, refresh, ok=False, error=type(error).__name__)
                if cached is None:
                    raise
                return Snapshot(cached.budget, cached.read_at, stale=True, error=str(error))
            self._cache = Snapshot(budget, now)
            self._trace(started, refresh, ok=True, groups=len(budget.groups))
            return self._cache

    def cycle_elapsed(self, budget: Budget) -> float:
        """Fracción del ciclo que ya pasó (0 a 1). El día de fin cuenta completo."""
        tz = self.ctx.config.tz
        start = datetime.combine(budget.start, datetime.min.time(), tz)
        end = datetime.combine(budget.end + timedelta(days=1), datetime.min.time(), tz)
        total = (end - start).total_seconds()
        if total <= 0:
            return 1.0
        return min(1.0, max(0.0, (self.ctx.now() - start).total_seconds() / total))

    def router(self) -> Any:
        from harness.modules.finances.api import build_router  # FastAPI solo si hay web

        return build_router(self)

    def _trace(self, started: float, refresh: bool, **meta: Any) -> None:
        # Solo metadatos: nunca montos, nombres de grupos, la llave ni el ID de la hoja.
        ms = round((time.perf_counter() - started) * 1000)
        self.ctx.trace("finances_read", refresh=refresh, ms=ms, **meta)
