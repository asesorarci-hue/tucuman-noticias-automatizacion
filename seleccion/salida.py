"""Escribe el ranking del día en .xlsx, .csv y .json."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

COLUMNAS = ["#", "IRT", "Decisión", "Sección", "Tema", "Fuente para citar", "Medios A/B",
            "Todas las fuentes", "Primer reporte (hora Tucumán)", "C", "I", "A", "T", "H", "L", "Notas", "Editor"]
ANCHOS = dict(zip("ABCDEFGHIJKLMNOPQ", [5, 6, 30, 12, 48, 22, 9, 36, 14, 4, 4, 4, 4, 4, 4, 42, 12]))


def _local(iso: str) -> datetime:
    return (datetime.fromisoformat(iso) - timedelta(hours=3)).replace(tzinfo=None)


def escribir(filas: list[dict], carpeta: Path, fecha: str) -> dict[str, Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    base = carpeta / f"seleccion-{fecha}"

    wb = Workbook()
    ws = wb.active
    ws.title = f"Ranking {fecha[8:10]}-{fecha[5:7]}"
    ws.append(COLUMNAS)
    for k, f in enumerate(filas, 2):
        nombre = f["fuente"].replace('"', "'")
        ws.append([f["n"], f"=ROUND(10*(0.25*J{k}+0.25*K{k}+0.15*L{k}+0.2*M{k}+0.1*N{k}+0.05*O{k}),0)",
                   f["decision"], f["seccion"], f["tema"], f'=HYPERLINK("{f["link"]}","{nombre}")',
                   f["medios_ab"], f["todas"], _local(f["primer_reporte"]),
                   f["C"], f["I"], f["A"], f["T"], f["H"], f["L"], f["nota"] or None, None])
        ws.cell(k, 9).number_format = "dd/mm hh:mm"
        ws.cell(k, 2).font = Font(bold=True)
        for c in (5, 8, 16):
            ws.cell(k, c).alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in ANCHOS.items():
        ws.column_dimensions[col].width = w
    for c in ws[1]:
        c.fill = PatternFill("solid", fgColor="F3F3F3")
    n = len(filas) + 1
    if filas:
        dv = DataValidation(type="list", formula1='"Tomar,Combinar,Chequear,Descartar"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"Q2:Q{n}")
        tabla = Table(displayName="Ranking", ref=f"A1:Q{n}")
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        ws.add_table(tabla)
    ws.freeze_panes = "C2"
    wb.save(base.with_suffix(".xlsx"))

    with open(base.with_suffix(".csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([c for c in COLUMNAS if c != "Editor"] + ["Link"])
        for f in filas:
            w.writerow([f["n"], f["IRT"], f["decision"], f["seccion"], f["tema"], f["fuente"], f["medios_ab"],
                        f["todas"], _local(f["primer_reporte"]).strftime("%d/%m %H:%M"),
                        f["C"], f["I"], f["A"], f["T"], f["H"], f["L"], f["nota"], f["link"]])

    base.with_suffix(".json").write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"xlsx": base.with_suffix(".xlsx"), "csv": base.with_suffix(".csv"), "json": base.with_suffix(".json")}
