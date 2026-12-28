"""Redacta los temas marcados "Tomar" y los carga como borrador.

    python -m redaccion                  # temas de hoy
    python -m redaccion --fecha 2026-12-16
    python -m redaccion --tema "texto exacto del tema" --sin-planilla   # prueba local

Pasos por tema: lee las notas de la selección del día (salidas/AAAA-MM-DD/),
Claude redacta, se guarda en salidas/AAAA-MM-DD/borradores/, se carga en WordPress
si está configurado, y se agrega un renglón en la pestaña "Borradores" de la planilla.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import config, redactar, wordpress


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:80]


def cargar_dia(carpeta: Path, fecha: str) -> tuple[dict[str, dict], dict[str, list[dict]]]:
    """Filas de la selección por tema, y las notas de cada tema."""
    filas = json.loads((carpeta / f"seleccion-{fecha}.json").read_text(encoding="utf-8"))
    temas = json.loads((carpeta / "temas.json").read_text(encoding="utf-8"))
    notas = json.loads((carpeta / "candidatas.json").read_text(encoding="utf-8"))["notas"]
    por_id = {n["id"]: n for n in notas}
    notas_tema = {t["titulo_trabajo"]: [por_id[i] for i in t["ids"] if i in por_id] for t in temas}
    return {f["tema"]: f for f in filas}, notas_tema


def subir(nota: dict) -> tuple[str, str]:
    """Devuelve (link de WordPress, estado)."""
    if nota["titulo"] == redactar.SIN_FUENTE or not nota["cuerpo_html"].strip():
        return "", "Sin fuente confiable: no se redactó"
    if not wordpress.configurado():
        return "", "Texto listo (WordPress sin conectar)"
    try:
        return wordpress.crear_borrador(nota), "Borrador en WordPress"
    except Exception as e:  # noqa: BLE001 - el texto ya está guardado; se reintenta en la próxima corrida
        print(f"  WordPress: {e}", file=sys.stderr)
        return "", f"Error al subir: {str(e)[:80]}"


def main() -> None:
    p = argparse.ArgumentParser(description="Redacción de borradores de Tucumán Noticias")
    p.add_argument("--fecha", help="día de la selección (AAAA-MM-DD); por defecto, hoy en Tucumán")
    p.add_argument("--salida", default="salidas")
    p.add_argument("--tema", action="append", help="redactar este tema sin leer la planilla (se puede repetir)")
    p.add_argument("--sin-planilla", action="store_true", help="no leer ni escribir la planilla de Google")
    p.add_argument("--tope", type=int, default=config.TOPE_POR_CORRIDA)
    a = p.parse_args()

    fecha = a.fecha or (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%d")
    carpeta = Path(a.salida) / fecha
    if not (carpeta / f"seleccion-{fecha}.json").exists():
        print(f"No hay selección del {fecha} en {carpeta}.")
        return
    filas, notas_tema = cargar_dia(carpeta, fecha)
    dir_borr = carpeta / "borradores"
    dir_borr.mkdir(exist_ok=True)

    usar_planilla = bool(os.environ.get("GOOGLE_SHEET_ID")) and not a.sin_planilla
    ws, hechos = None, {}
    if usar_planilla:
        from seleccion import planilla_google
        from . import planilla
        ws = planilla.hoja()
        hechos = planilla.ya_hechos(ws)
    if a.tema:
        temas = a.tema
    elif usar_planilla:
        temas = [f["Tema"] for f in planilla_google.leer_marcas(fecha, "Tomar")]
    else:
        print("Sin planilla de Google: indicá los temas con --tema.")
        return

    pendientes = [t for t in temas if (fecha, t) not in hechos and not (dir_borr / f"{slug(t)}.json").exists()]
    print(f"Marcados Tomar: {len(temas)}. Ya redactados: {len(temas) - len(pendientes)}. "
          f"Se redactan ahora: {min(len(pendientes), a.tope)}.")

    for tema in pendientes[:a.tope]:
        fila = filas.get(tema)
        if not fila:
            print(f"- No encontré el tema en la selección: {tema}")
            continue
        print(f"- {tema}")
        try:
            nota = redactar.redactar(fila, notas_tema.get(tema, []), fecha)
        except Exception as e:  # noqa: BLE001 - un tema que falla no frena al resto
            print(f"  No se pudo redactar: {e}", file=sys.stderr)
            if ws:
                planilla.agregar(ws, planilla.fila(fecha, tema, None, "", f"Error al redactar: {str(e)[:80]}"))
            continue
        nota.update({"tema": tema, "fecha": fecha})
        wp, estado = subir(nota)
        nota.update({"wordpress": wp, "estado": estado})
        (dir_borr / f"{slug(tema)}.json").write_text(json.dumps(nota, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  {estado}: {nota['titulo']}")
        if ws:
            planilla.agregar(ws, planilla.fila(fecha, tema, nota, wp, estado))

    # Textos ya redactados que todavía no están en WordPress (por ejemplo, porque se
    # conectó después): se suben ahora y se actualiza su renglón.
    if wordpress.configurado():
        for archivo in sorted(dir_borr.glob("*.json")):
            nota = json.loads(archivo.read_text(encoding="utf-8"))
            if nota.get("wordpress") or not nota["cuerpo_html"].strip():
                continue
            wp, estado = subir(nota)
            if not wp:
                continue
            nota.update({"wordpress": wp, "estado": estado})
            archivo.write_text(json.dumps(nota, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"- Subido a WordPress: {nota['titulo']}")
            if ws and (fecha, nota["tema"]) in hechos:
                r = hechos[(fecha, nota["tema"])]
                ws.update(range_name=f"J{r}:K{r}", values=[[wp, estado]])


if __name__ == "__main__":
    main()
