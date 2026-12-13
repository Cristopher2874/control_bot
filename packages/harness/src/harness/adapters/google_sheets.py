"""Lee la pestaña Presupuesto de la hoja de finanzas (T14.1). Solo lectura.

La hoja ya hace todas las cuentas: aquí no se suma nada, solo se copian sus celdas.

- ``Presupuesto!B2:B6``: B2 inicio y B3 fin del ciclo (números de serie), B5 total de
  topes, B6 total gastado. B4 es una regla interna de la hoja y se ignora.
- ``Presupuesto!A8:H``: un grupo por fila hasta la primera fila vacía. A grupo, E tope,
  F se paga con, G gastado, H fracción consumida (1.0 = 100 %). B, C y D son reglas internas.

Seguridad: la llave de la cuenta de servicio solo la abre ``google-auth`` en esta PC para
firmar la petición de un token. A la red solo salen ese token (con scope de solo lectura) y
el ID de la hoja. Ningún error incluye la llave, el token ni los valores de la hoja.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

SCOPES = ("https://www.googleapis.com/auth/spreadsheets.readonly",)
SUMMARY_RANGE = "Presupuesto!B2:B6"
GROUPS_RANGE = "Presupuesto!A8:H"
API = "https://sheets.googleapis.com/v4/spreadsheets"
TIMEOUT_S = 10

# Día 0 de los números de serie de Sheets (igual que Excel, con su año bisiesto fantasma).
SERIAL_EPOCH = date(1899, 12, 30)
SHEET_ID = re.compile(r"[\w-]+")

# Posición de cada columna dentro de A:H.
NAME, CAP, PAID_WITH, SPENT, FRACTION = 0, 4, 5, 6, 7
# Posición de cada celda dentro de B2:B6.
START, END, TOTAL_CAP, TOTAL_SPENT = 0, 1, 3, 4


class SheetsError(Exception):
    """La hoja no se pudo leer. El mensaje es seguro de mostrar y de registrar."""


@dataclass(frozen=True)
class BudgetGroup:
    name: str
    cap: float
    paid_with: str
    spent: float
    fraction: float  # tal cual la columna H: 1.0 = 100 %, puede pasar de 1


@dataclass(frozen=True)
class Budget:
    start: date
    end: date
    total_cap: float
    total_spent: float
    groups: tuple[BudgetGroup, ...]


def spreadsheet_id(text: str) -> str:
    """Acepta la URL completa o solo el ID. Rechaza cualquier otra cosa.

    El ID va dentro de la URL de la API: validarlo evita que un valor raro cambie a qué
    ruta se llama.
    """
    found = re.search(r"/d/([\w-]+)", text)
    candidate = found.group(1) if found else text.strip()
    if not SHEET_ID.fullmatch(candidate):
        raise SheetsError("HARNESS_GOOGLE_SHEETS_ID is not a valid sheet ID or URL.")
    return candidate


def number(cell: Any) -> float:
    """Una celda vacía, de texto o con error (``#DIV/0!``) cuenta como 0."""
    if isinstance(cell, bool) or not isinstance(cell, int | float):
        return 0.0
    return float(cell)


def serial_date(cell: Any, label: str) -> date:
    if isinstance(cell, bool) or not isinstance(cell, int | float):
        raise SheetsError(f"Presupuesto: {label} is not a date.")
    return SERIAL_EPOCH + timedelta(days=int(cell))


def _cell(row: list[Any], index: int) -> Any:
    # La API recorta las celdas vacías del final de cada fila.
    return row[index] if index < len(row) else ""


def parse_budget(summary: list[list[Any]], rows: list[list[Any]]) -> Budget:
    """Convierte los valores de los dos rangos (sin formato) en un ``Budget``."""
    column = [_cell(row, 0) for row in summary]  # B2:B6 llega como una fila por celda
    groups: list[BudgetGroup] = []
    for row in rows:
        name = str(_cell(row, NAME)).strip()
        if not name:
            break  # la primera fila vacía cierra la tabla (lo de abajo son notas)
        groups.append(
            BudgetGroup(
                name=name,
                cap=number(_cell(row, CAP)),
                paid_with=str(_cell(row, PAID_WITH)).strip(),
                spent=number(_cell(row, SPENT)),
                fraction=number(_cell(row, FRACTION)),
            )
        )
    return Budget(
        start=serial_date(_cell(column, START), "B2 (cycle start)"),
        end=serial_date(_cell(column, END), "B3 (cycle end)"),
        total_cap=number(_cell(column, TOTAL_CAP)),
        total_spent=number(_cell(column, TOTAL_SPENT)),
        groups=tuple(groups),
    )


class GoogleSheetsReader:
    """Lee el presupuesto con una cuenta de servicio de solo lectura."""

    def __init__(self, key_file: Path, sheet: str) -> None:
        self.key_file = key_file
        self.sheet_id = spreadsheet_id(sheet)

    def read_budget(self) -> Budget:
        # Importes aquí: google-auth solo se carga si el módulo de finanzas se usa.
        from google.auth.exceptions import GoogleAuthError
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2 import service_account
        from requests import RequestException

        if not self.key_file.is_file():
            raise SheetsError("HARNESS_GOOGLE_SHEETS_KEY does not point to a file.")
        try:
            credentials = service_account.Credentials.from_service_account_file(
                str(self.key_file), scopes=list(SCOPES)
            )
            with AuthorizedSession(credentials) as session:
                response = session.get(
                    f"{API}/{self.sheet_id}/values:batchGet",
                    params={
                        "ranges": [SUMMARY_RANGE, GROUPS_RANGE],
                        "valueRenderOption": "UNFORMATTED_VALUE",
                        "dateTimeRenderOption": "SERIAL_NUMBER",
                        "majorDimension": "ROWS",
                    },
                    timeout=TIMEOUT_S,
                )
        except (GoogleAuthError, ValueError) as error:
            # ValueError: la llave no es un JSON de cuenta de servicio válido.
            raise SheetsError(f"Service account key rejected ({type(error).__name__}).") from None
        except RequestException as error:
            raise SheetsError(f"Could not reach Google ({type(error).__name__}).") from None

        if response.status_code != 200:
            hint = {
                400: " Check that a tab named 'Presupuesto' exists.",
                403: " Share the sheet (viewer) with the service account and enable the API.",
                404: " Check the sheet ID.",
            }.get(response.status_code, "")
            raise SheetsError(f"Google answered {response.status_code}.{hint}")

        ranges = response.json().get("valueRanges", [])
        if len(ranges) != 2:
            raise SheetsError("Unexpected answer from the Sheets API.")
        return parse_budget(ranges[0].get("values", []), ranges[1].get("values", []))
