"""Publica la selección del día en una planilla de Google, una pestaña por día.

Los editores marcan en la columna Editor qué hacer con cada tema. El paso de
redacción lee después los temas marcados "Tomar" con `leer_marcas`.

Configuración (secretos del repositorio):
- GOOGLE_SERVICE_ACCOUNT_JSON: la clave JSON de la cuenta de servicio.
- GOOGLE_SHEET_ID: el id de la planilla (lo que va entre /d/ y /edit en su link),
  compartida con el mail de la cuenta de servicio como Editor.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta

import gspread

COLUMNAS = ["#", "IRT", "Editor", "Decisión", "Sección", "Tema", "Fuente para citar",
            "Medios A/B", "Todas las fuentes", "Primer reporte", "C", "I", "A", "T", "H", "L", "Notas"]
COL_EDITOR = COLUMNAS.index("Editor")
COL_TEMA = COLUMNAS.index("Tema")
OPCIONES_EDITOR = ["Tomar", "Combinar", "Chequear", "Descartar"]
ANCHOS = [40, 50, 100, 230, 95, 380, 150, 80, 260, 110, 35, 35, 35, 35, 35, 35, 320]


def _texto(v):
    return {"userEnteredValue": {"stringValue": "" if v is None else str(v)}}


def _numero(v):
    return {"userEnteredValue": {"numberValue": v}}


def _link(texto, url):
    return {"userEnteredValue": {"stringValue": texto},
            "userEnteredFormat": {"textFormat": {"link": {"uri": url}}}}


def _irt(fila: int):
    # Sin decimales ni funciones, para que la fórmula funcione en cualquier
    # configuración regional de la planilla. Se muestra redondeada.
    r = fila
    return {"userEnteredValue": {"formulaValue":
            f"=(25*K{r}+25*L{r}+15*M{r}+20*N{r}+10*O{r}+5*P{r})/10"},
            "userEnteredFormat": {"numberFormat": {"type": "NUMBER", "pattern": "0"},
                                  "textFormat": {"bold": True}}}


def _hora(iso: str) -> str:
    return (datetime.fromisoformat(iso) - timedelta(hours=3)).strftime("%d/%m %H:%M")


def filas_de_celdas(filas: list[dict], marcas: dict[str, str] | None = None) -> list[dict]:
    """Arma las filas (encabezado incluido) en el formato de la API de Sheets."""
    marcas = marcas or {}
    encabezado = {"values": [{"userEnteredValue": {"stringValue": c},
                              "userEnteredFormat": {"textFormat": {"bold": True},
                                                    "backgroundColor": {"red": .95, "green": .95, "blue": .95}}}
                             for c in COLUMNAS]}
    out = [encabezado]
    for k, f in enumerate(filas, 2):
        out.append({"values": [
            _numero(f["n"]), _irt(k), _texto(marcas.get(f["tema"], "")), _texto(f["decision"]),
            _texto(f["seccion"]), _texto(f["tema"]), _link(f["fuente"], f["link"]),
            _numero(f["medios_ab"]), _texto(f["todas"]), _texto(_hora(f["primer_reporte"])),
            _numero(f["C"]), _numero(f["I"]), _numero(f["A"]), _numero(f["T"]), _numero(f["H"]),
            _numero(f["L"]), _texto(f["nota"]),
        ]})
    return out


def pedidos(sheet_id: int, filas: list[dict], marcas: dict[str, str] | None = None) -> list[dict]:
    """Pedidos de batchUpdate que dejan la pestaña con datos, formato y desplegable."""
    n = len(filas) + 1
    reqs = [
        {"updateCells": {"start": {"sheetId": sheet_id, "rowIndex": 0, "columnIndex": 0},
                         "rows": filas_de_celdas(filas, marcas),
                         "fields": "userEnteredValue,userEnteredFormat"}},
        {"updateSheetProperties": {"properties": {"sheetId": sheet_id,
                                                  "gridProperties": {"frozenRowCount": 1, "frozenColumnCount": 3}},
                                   "fields": "gridProperties.frozenRowCount,gridProperties.frozenColumnCount"}},
        {"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 1, "endRowIndex": n,
                                  "startColumnIndex": 0, "endColumnIndex": len(COLUMNAS)},
                        "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"}},
                        "fields": "userEnteredFormat.wrapStrategy,userEnteredFormat.verticalAlignment"}},
    ]
    if filas:
        reqs.append({"setDataValidation": {
            "range": {"sheetId": sheet_id, "startRowIndex": 1, "endRowIndex": n,
                      "startColumnIndex": COL_EDITOR, "endColumnIndex": COL_EDITOR + 1},
            "rule": {"condition": {"type": "ONE_OF_LIST",
                                   "values": [{"userEnteredValue": o} for o in OPCIONES_EDITOR]},
                     "strict": True, "showCustomUi": True}}})
    for i, w in enumerate(ANCHOS):
        reqs.append({"updateDimensionProperties": {
            "range": {"sheetId": sheet_id, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
            "properties": {"pixelSize": w}, "fields": "pixelSize"}})
    return reqs


def _abrir() -> gspread.Spreadsheet:
    cred = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    return gspread.service_account_from_dict(cred).open_by_key(os.environ["GOOGLE_SHEET_ID"])


def _marcas_existentes(ws: gspread.Worksheet) -> dict[str, str]:
    marcas = {}
    for fila in ws.get_all_values()[1:]:
        if len(fila) > COL_TEMA and fila[COL_EDITOR]:
            marcas[fila[COL_TEMA]] = fila[COL_EDITOR]
    return marcas


def publicar(filas: list[dict], fecha: str) -> str:
    """Escribe la pestaña `fecha` (AAAA-MM-DD). Si ya existe, la rehace y
    conserva las marcas de los editores en los temas que siguen. Devuelve el link."""
    sh = _abrir()
    marcas = {}
    try:
        ws = sh.worksheet(fecha)
        marcas = _marcas_existentes(ws)
        ws.clear()
        if ws.row_count < len(filas) + 1:
            ws.add_rows(len(filas) + 1 - ws.row_count)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=fecha, rows=max(len(filas) + 20, 100), cols=len(COLUMNAS), index=0)
    sh.batch_update({"requests": pedidos(ws.id, filas, marcas)})
    return f"{sh.url}#gid={ws.id}"


def leer_marcas(fecha: str, marca: str = "Tomar") -> list[dict]:
    """Temas de la pestaña `fecha` que un editor marcó con `marca`."""
    ws = _abrir().worksheet(fecha)
    filas = ws.get_all_records(expected_headers=COLUMNAS)
    return [f for f in filas if str(f.get("Editor", "")).strip() == marca]
