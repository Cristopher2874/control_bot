# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "google-api-python-client",
#     "google-auth",
#     "python-dotenv",
# ]
# ///
"""Prueba de conexión: lee la hoja de finanzas y suma los gastos por categoría.

Solo lectura. Usa una cuenta de servicio cuya llave JSON está en la ruta de
``HARNESS_GOOGLE_SHEETS_KEY`` y el ID de la hoja en ``HARNESS_GOOGLE_SHEETS_ID``
(entorno o ``.env``).

Uso, desde la raíz del repo::

    uv run lab/experiments/sheets_probe.py            # lista los periodos
    uv run lab/experiments/sheets_probe.py <periodo>  # suma ese periodo
"""

import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import dotenv_values
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

KEY_VAR = "HARNESS_GOOGLE_SHEETS_KEY"
ID_VAR = "HARNESS_GOOGLE_SHEETS_ID"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
RANGE = "Finanzas!A5:I"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

# Posición de cada columna dentro del rango A:I.
TIPO, MONTO, CATEGORIA, PERIODO = 1, 2, 3, 7
ANCHO = 9


def variable(nombre: str) -> str:
    valor = os.environ.get(nombre) or dotenv_values(ENV_FILE).get(nombre)
    if not valor:
        sys.exit(f"Falta {nombre} en el entorno o en {ENV_FILE}")
    return valor


def ruta_de_la_llave() -> Path:
    ruta = Path(variable(KEY_VAR))
    if not ruta.is_file():
        sys.exit(f"{KEY_VAR} no apunta a un archivo: {ruta}")
    return ruta


def id_de_la_hoja(texto: str) -> str:
    """Acepta la URL completa o solo el ID (lo que va entre /d/ y /edit)."""
    encontrado = re.search(r"/d/([\w-]+)", texto)
    return encontrado.group(1) if encontrado else texto


def leer_filas(llave: Path, hoja_id: str) -> list[list[object]]:
    credenciales = service_account.Credentials.from_service_account_file(str(llave), scopes=SCOPES)
    cliente = build("sheets", "v4", credentials=credenciales)
    peticion = (
        cliente.spreadsheets()
        .values()
        .get(
            spreadsheetId=hoja_id,
            range=RANGE,
            valueRenderOption="UNFORMATTED_VALUE",
            # Sin esto, una fecha en la columna de periodo llegaría como número de serie.
            dateTimeRenderOption="FORMATTED_STRING",
        )
    )
    try:
        respuesta = peticion.execute()
    except HttpError as error:
        correo = json.loads(llave.read_text(encoding="utf-8")).get("client_email", "?")
        ayuda = {
            400: "Revisa que exista una pestaña llamada 'Finanzas'.",
            403: f"Comparte la hoja (como lector) con {correo} y habilita la Google Sheets API.",
            404: "Revisa el ID de la hoja.",
        }.get(error.resp.status, "")
        sys.exit(f"Google respondió {error.resp.status}: {error.reason}\n{ayuda}")
    # La API recorta las celdas vacías del final: se rellenan para indexar sin errores.
    return [fila + [""] * (ANCHO - len(fila)) for fila in respuesta.get("values", [])]


def texto(celda: object) -> str:
    if isinstance(celda, float) and celda.is_integer():
        celda = int(celda)
    return str(celda).strip()


def sumar_gastos(filas: list[list[object]], periodo: str) -> tuple[dict[str, float], int]:
    totales: defaultdict[str, float] = defaultdict(float)
    sin_monto = 0
    for fila in filas:
        if texto(fila[TIPO]) != "Gasto" or texto(fila[PERIODO]) != periodo:
            continue
        monto = fila[MONTO]
        if not isinstance(monto, int | float):
            sin_monto += 1
            continue
        totales[texto(fila[CATEGORIA]) or "(sin categoría)"] += monto
    return dict(totales), sin_monto


def main() -> None:
    parser = argparse.ArgumentParser(description="Lee la hoja de finanzas y suma los gastos.")
    parser.add_argument("periodo", nargs="?", help="valor de la columna H, tal como se ve")
    args = parser.parse_args()

    filas = leer_filas(ruta_de_la_llave(), id_de_la_hoja(variable(ID_VAR)))
    print(f"Conexión correcta: {len(filas)} filas leídas de {RANGE}")

    periodos = list(dict.fromkeys(texto(f[PERIODO]) for f in filas if texto(f[PERIODO])))
    if args.periodo is None:
        print("Periodos disponibles:", ", ".join(periodos) or "ninguno")
        return

    totales, sin_monto = sumar_gastos(filas, args.periodo)
    if not totales:
        disponibles = ", ".join(periodos) or "ninguno"
        print(f"Sin gastos en '{args.periodo}'. Periodos disponibles: {disponibles}")
    else:
        print(f"\nGastos de {args.periodo}:")
        for categoria, total in sorted(totales.items(), key=lambda par: par[1], reverse=True):
            print(f"  {categoria:<25} {total:>12,.2f}")
        print(f"  {'TOTAL':<25} {sum(totales.values()):>12,.2f}")
    if sin_monto:
        print(f"Aviso: {sin_monto} gastos con la columna C vacía o no numérica.")


if __name__ == "__main__":
    main()
