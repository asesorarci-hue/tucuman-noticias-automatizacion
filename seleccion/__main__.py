"""Corre la selección diaria: python -m seleccion [--sin-claude datos.json]"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import puntuar, recolectar, salida


def main() -> None:
    p = argparse.ArgumentParser(description="Selección diaria de noticias para Tucumán Noticias")
    p.add_argument("--salida", default="salidas", help="carpeta de salida")
    p.add_argument("--datos", help="usar candidatas ya recolectadas (json) en vez de bajarlas")
    p.add_argument("--temas", help="usar temas ya agrupados (json) en vez de llamar a Claude")
    a = p.parse_args()

    ahora = datetime.now(timezone.utc)
    fecha = (ahora - timedelta(hours=3)).strftime("%Y-%m-%d")
    carpeta = Path(a.salida) / fecha

    datos = json.loads(Path(a.datos).read_text()) if a.datos else recolectar.recolectar()
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "candidatas.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Candidatas: {len(datos['notas'])} notas, portada con {len(datos['portada'])} títulos")

    temas = json.loads(Path(a.temas).read_text()) if a.temas else puntuar.agrupar_con_claude(datos)
    (carpeta / "temas.json").write_text(json.dumps(temas, ensure_ascii=False, indent=1), encoding="utf-8")

    filas = puntuar.armar_ranking(temas, datos["notas"], ahora)
    archivos = salida.escribir(filas, carpeta, fecha)
    borradores = sum(f["decision"].startswith("Borrador") for f in filas)
    print(f"Temas: {len(filas)}. A borrador: {borradores}. Archivos: {', '.join(str(x) for x in archivos.values())}")


if __name__ == "__main__":
    main()
