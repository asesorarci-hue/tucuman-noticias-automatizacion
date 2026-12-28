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

from . import config, planilla, redactar, wordpress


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
        ERRORES.append(f"WordPress ({nota['titulo']}): {e}")
        return "", f"Error al subir: {str(e)[:80]}"


DIAS_A_REVISAR = 2  # hoy y el día anterior: un editor puede marcar tarde, o la selección de hoy no salió


def dias_a_procesar(salida: Path, hoy: str, n: int = DIAS_A_REVISAR) -> list[str]:
    """Los últimos `n` días con selección guardada, hasta hoy inclusive, del más viejo al más nuevo."""
    dias = sorted(d.name for d in salida.glob("????-??-??")
                  if d.name <= hoy and (d / f"seleccion-{d.name}.json").exists())
    return dias[-n:]


ERRORES: list[str] = []


def procesar_dia(fecha: str, salida: Path, temas_pedidos: list[str] | None, ws, hechos: dict, tope: int) -> int:
    """Redacta los temas marcados de un día. Devuelve cuántos redactó."""
    carpeta = salida / fecha
    filas, notas_tema = cargar_dia(carpeta, fecha)
    dir_borr = carpeta / "borradores"
    dir_borr.mkdir(exist_ok=True)

    if temas_pedidos:
        temas = temas_pedidos
    else:
        from seleccion import planilla_google
        try:
            temas = [f["Tema"] for f in planilla_google.leer_marcas(fecha, "Tomar")]
        except Exception as e:  # noqa: BLE001 - p. ej. la pestaña del día no existe
            print(f"{fecha}: no pude leer las marcas ({e}).")
            return 0

    pendientes = [t for t in temas if (fecha, t) not in hechos and not (dir_borr / f"{slug(t)}.json").exists()]
    print(f"{fecha}: marcados Tomar: {len(temas)}. Ya redactados: {len(temas) - len(pendientes)}. "
          f"Se redactan ahora: {min(len(pendientes), tope)}.")

    hechos_ahora = 0
    for tema in pendientes[:tope]:
        fila = filas.get(tema)
        if not fila:
            print(f"- No encontré el tema en la selección: {tema}")
            continue
        print(f"- {tema}")
        try:
            nota = redactar.redactar(fila, notas_tema.get(tema, []), fecha)
        except Exception as e:  # noqa: BLE001 - un tema que falla no frena al resto
            print(f"  No se pudo redactar: {e}", file=sys.stderr)
            ERRORES.append(f"{tema}: {e}")
            if ws:
                planilla.agregar(ws, planilla.fila(fecha, tema, None, "", f"Error al redactar: {str(e)[:80]}"))
            continue
        hechos_ahora += 1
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
    return hechos_ahora


def main() -> None:
    p = argparse.ArgumentParser(description="Redacción de borradores de Tucumán Noticias")
    p.add_argument("--fecha", help="día de la selección (AAAA-MM-DD); por defecto, hoy y el día anterior")
    p.add_argument("--salida", default="salidas")
    p.add_argument("--tema", action="append", help="redactar este tema sin leer la planilla (se puede repetir)")
    p.add_argument("--sin-planilla", action="store_true", help="no leer ni escribir la planilla de Google")
    p.add_argument("--tope", type=int, default=config.TOPE_POR_CORRIDA)
    a = p.parse_args()

    salida = Path(a.salida)
    hoy = (datetime.now(timezone.utc) - timedelta(hours=3)).strftime("%Y-%m-%d")
    if a.fecha:
        dias = [a.fecha] if (salida / a.fecha / f"seleccion-{a.fecha}.json").exists() else []
    else:
        dias = dias_a_procesar(salida, hoy)
    if not dias:
        print(f"No hay selección guardada para {a.fecha or hoy} en {salida}.")
        return

    usar_planilla = bool(os.environ.get("GOOGLE_SHEET_ID")) and not a.sin_planilla
    if not usar_planilla and not a.tema:
        print("Sin planilla de Google: indicá los temas con --tema.")
        return
    ws, hechos = None, {}
    if usar_planilla:
        ws = planilla.hoja()
        hechos = planilla.ya_hechos(ws)

    if bool(os.environ.get("WP_USER")) != bool(os.environ.get("WP_APP_PASSWORD")):
        falta = "WP_APP_PASSWORD" if os.environ.get("WP_USER") else "WP_USER"
        print(f"AVISO: falta el secreto {falta}; los textos no se suben a WordPress.")
        ERRORES.append(f"Falta el secreto {falta}")
    print(f"Días a revisar: {', '.join(dias)}")
    tope = a.tope
    for fecha in (dias[-1:] if a.tema else dias):
        tope -= procesar_dia(fecha, salida, a.tema, ws, hechos, max(tope, 0))
    if ERRORES:
        # Que la corrida quede en rojo en Actions, para que se vea que algo falló.
        print(f"\nTerminó con {len(ERRORES)} problema(s):", file=sys.stderr)
        for e in ERRORES:
            print(f"- {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
