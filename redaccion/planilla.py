"""Pestaña "Borradores" de la planilla de Google: un renglón por nota redactada.

Sirve para que los editores lean el texto aunque WordPress no esté conectado, y
para no redactar dos veces el mismo tema (fecha + tema).
"""
from __future__ import annotations

import html
import re

import gspread

from seleccion.planilla_google import _abrir

from . import config

COLUMNAS = ["Fecha", "Tema", "Sección", "Título", "Bajada", "Texto", "Fuentes",
            "Para el editor", "Foto sugerida", "WordPress", "Estado"]
ANCHOS = [90, 250, 90, 300, 300, 500, 300, 300, 200, 200, 120]


def html_a_texto(h: str) -> str:
    t = re.sub(r"</(p|h3|ul)>", "\n\n", h)
    t = re.sub(r"</li>", "\n", t)
    t = re.sub(r"<li[^>]*>", "• ", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"[ \t]*\n[ \t]*", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def fila(fecha: str, tema: str, nota: dict | None, wp: str, estado: str) -> list[str]:
    if not nota:
        return [fecha, tema, "", "", "", "", "", "", "", wp, estado]
    fuentes = "\n".join(f"{f['medio']}: {f['url']}" for f in nota["fuentes"])
    return [fecha, tema, nota["seccion"], nota["titulo"], nota["bajada"],
            html_a_texto(nota["cuerpo_html"]), fuentes,
            "\n".join(f"• {x}" for x in nota["para_el_editor"]), nota["foto_sugerida"], wp, estado]


def hoja(sh: gspread.Spreadsheet | None = None) -> gspread.Worksheet:
    sh = sh or _abrir()
    try:
        return sh.worksheet(config.PESTANA_BORRADORES)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=config.PESTANA_BORRADORES, rows=200, cols=len(COLUMNAS))
        ws.append_row(COLUMNAS)
        reqs = [{"repeatCell": {"range": {"sheetId": ws.id, "startRowIndex": 0, "endRowIndex": 1},
                                "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                                "fields": "userEnteredFormat.textFormat.bold"}},
                {"updateSheetProperties": {"properties": {"sheetId": ws.id,
                                                          "gridProperties": {"frozenRowCount": 1}},
                                           "fields": "gridProperties.frozenRowCount"}},
                {"repeatCell": {"range": {"sheetId": ws.id, "startRowIndex": 1},
                                "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"}},
                                "fields": "userEnteredFormat.wrapStrategy,userEnteredFormat.verticalAlignment"}}]
        reqs += [{"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
            "properties": {"pixelSize": w}, "fields": "pixelSize"}} for i, w in enumerate(ANCHOS)]
        sh.batch_update({"requests": reqs})
        return ws


def ya_hechos(ws: gspread.Worksheet) -> dict[tuple[str, str], int]:
    """(fecha, tema) -> número de renglón, para los temas ya redactados.
    Los que fallaron ("Error al redactar") no cuentan: se reintentan."""
    hechos = {}
    for i, f in enumerate(ws.get_all_values()[1:], 2):
        f = f + [""] * (len(COLUMNAS) - len(f))
        if f[0] and f[1] and not f[10].startswith("Error al redactar"):
            hechos[(f[0], f[1])] = i
    return hechos


def agregar(ws: gspread.Worksheet, renglon: list[str]) -> None:
    ws.append_row(renglon, value_input_option="RAW")
