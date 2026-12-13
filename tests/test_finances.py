"""Finanzas (T14.1). Datos ficticios: nunca montos reales (el repo es público)."""

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from harness.adapters.google_sheets import Budget, SheetsError, parse_budget, spreadsheet_id
from harness.kernel import Kernel
from harness.modules.finances import FinancesModule
from harness_web.main import create_app

TZ = ZoneInfo("America/Mexico_City")

# Lo que devuelve la API con UNFORMATTED_VALUE. 45658 = 2025-01-01, 45688 = 2025-01-31.
SUMMARY = [[45658], [45688], ["excluded word"], [1000], [430.5]]
ROWS = [
    ["Food", "Food", "", "", 400, "Meal vouchers", 520, 1.3],
    ["Transport", "Transport", "", "", 100, "Cash", 0, 0],
    ["Extras", "", "", "", 500, "Cash"],  # la API recorta las celdas vacías del final
    [],
    ["Extras has no category of its own: overruns and ungrouped spending go here."],
]


def test_reads_the_sheet_as_it_is():
    budget = parse_budget(SUMMARY, ROWS)

    assert (budget.start, budget.end) == (date(2025, 1, 1), date(2025, 1, 31))
    assert (budget.total_cap, budget.total_spent) == (1000, 430.5)
    # La tabla termina en la primera fila vacía: la nota de abajo no es un grupo.
    assert [g.name for g in budget.groups] == ["Food", "Transport", "Extras"]
    food = budget.groups[0]
    assert (food.cap, food.paid_with, food.spent, food.fraction) == (400, "Meal vouchers", 520, 1.3)


def test_cycle_without_spending_is_all_zero():
    summary = [[45658], [45688], [""], [600], [0]]
    rows = [
        ["Food", "Food", "", "", 400, "Cash", 0, 0],
        ["Gifts", "Gifts", "", "", 0, "Cash", 0, "#DIV/0!"],  # tope 0: la hoja da error
    ]

    budget = parse_budget(summary, rows)

    assert budget.total_spent == 0
    assert [(g.spent, g.fraction) for g in budget.groups] == [(0, 0), (0, 0)]


def test_missing_cycle_dates_fail_clearly():
    with pytest.raises(SheetsError, match="B2"):
        parse_budget([[""], [45688]], ROWS)


def test_sheet_id_accepts_url_and_rejects_anything_else():
    assert spreadsheet_id("https://docs.google.com/spreadsheets/d/abc_DEF-123/edit#gid=0") == (
        "abc_DEF-123"
    )
    assert spreadsheet_id("abc_DEF-123") == "abc_DEF-123"
    with pytest.raises(SheetsError):
        spreadsheet_id("../other?x=1")


# --- endpoint y caché -----------------------------------------------------------------


class FakeSheet:
    """Lector falso: cuenta las lecturas y puede fallar como la API real."""

    def __init__(self) -> None:
        self.reads = 0
        self.failing = False

    def read_budget(self) -> Budget:
        self.reads += 1
        if self.failing:
            raise SheetsError("Google answered 503.")
        return parse_budget(SUMMARY, ROWS)


@pytest.fixture
def web(tmp_path: Path):
    """App web con solo finances, un reloj que se puede mover y la hoja falsa."""
    clock = {"now": datetime(2025, 1, 16, 12, 0, tzinfo=TZ)}
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "app.yaml").write_text(
        "modules: [finances]\n"
        "module_config: { finances: { key_file: 'secret/key.json', sheet: 'fake-sheet-id' } }\n",
        encoding="utf-8",
    )
    kernel = Kernel.from_config(
        config_dir, {"finances": FinancesModule}, data_dir=tmp_path / "data",
        clock=lambda: clock["now"],
    )
    sheet = FakeSheet()
    module = kernel.modules["finances"]
    assert isinstance(module, FinancesModule)
    module.source = sheet
    return TestClient(create_app(kernel)), sheet, clock


def test_endpoint_shows_the_sheet_values(web):
    client, _, _ = web

    body = client.get("/api/finances/").json()

    assert body["cycle"] == {"start": "2025-01-01", "end": "2025-01-31", "elapsed": 0.5}
    assert body["total"] == {"cap": 1000, "spent": 430.5, "fraction": 0.4305}
    assert body["groups"][0] == {
        "name": "Food", "cap": 400, "spent": 520, "fraction": 1.3, "paid_with": "Meal vouchers",
    }
    assert body["stale"] is False
    # La llave y el ID de la hoja nunca llegan al front.
    assert "key.json" not in str(body) and "fake-sheet-id" not in str(body)


def test_cache_lasts_ten_minutes_and_refresh_skips_it(web):
    client, sheet, clock = web

    client.get("/api/finances/")
    clock["now"] += timedelta(minutes=9)
    client.get("/api/finances/")
    assert sheet.reads == 1

    client.get("/api/finances/", params={"refresh": "true"})
    assert sheet.reads == 2

    clock["now"] += timedelta(minutes=11)
    client.get("/api/finances/")
    assert sheet.reads == 3


def test_api_failure_returns_last_reading_as_stale(web):
    client, sheet, clock = web
    first = client.get("/api/finances/").json()
    sheet.failing = True

    body = client.get("/api/finances/", params={"refresh": "true"}).json()

    assert body["stale"] is True and body["error"]
    assert body["read_at"] == first["read_at"]
    assert body["groups"] == first["groups"]


def test_api_failure_without_previous_reading_is_an_error(web):
    client, sheet, _ = web
    sheet.failing = True

    response = client.get("/api/finances/")

    assert response.status_code == 502
    assert response.json()["detail"] == "Google answered 503."


def test_not_configured_says_so(tmp_path: Path):
    # Sin HARNESS_GOOGLE_SHEETS_KEY / _ID: la página lo dice en vez de romperse.
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "app.yaml").write_text("modules: [finances]\n", encoding="utf-8")
    kernel = Kernel.from_config(config_dir, {"finances": FinancesModule}, data_dir=tmp_path)

    response = TestClient(create_app(kernel)).get("/api/finances/")

    assert response.status_code == 503
    assert "HARNESS_GOOGLE_SHEETS_KEY" in response.json()["detail"]
