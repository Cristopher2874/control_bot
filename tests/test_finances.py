"""Finanzas (T14.1). Datos ficticios: nunca montos reales (el repo es público)."""

from datetime import date

import pytest
from harness.adapters.google_sheets import SheetsError, parse_budget, spreadsheet_id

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
