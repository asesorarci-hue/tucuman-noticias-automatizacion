import json
from datetime import datetime, timezone
from pathlib import Path

from seleccion import puntuar, recolectar

DATOS = Path(__file__).parent / "datos"
AHORA = datetime(2026, 12, 14, 15, 35, tzinfo=timezone.utc)


def test_irt_formula_y_redondeo():
    assert puntuar.irt(10, 10, 10, 10, 10, 8) == 99
    assert puntuar.irt(10, 6, 8, 5, 10, 9) == 77  # 76,5 redondea hacia arriba como la planilla


def test_traccion_escala():
    assert puntuar.traccion(0, False) == 0
    assert puntuar.traccion(2, False) == 1
    assert puntuar.traccion(4, True) == 5
    assert puntuar.traccion(9, True, True) == 10


def test_niveles():
    assert puntuar.nivel("La Gaceta") == "A"
    assert puntuar.nivel("Enterate Noticias") == "C"
    assert puntuar.nivel("el tucumano") == "B"


def _ranking():
    datos = json.loads((DATOS / "candidatas-2026-12-14.json").read_text())
    temas = json.loads((DATOS / "temas-2026-12-14.json").read_text())
    return puntuar.armar_ranking(temas, datos["notas"], AHORA)


def test_ranking_del_14_12():
    f = _ranking()
    assert f[0]["alerta"] and f[0]["decision"].startswith("Borrador ya")
    assert puntuar.nivel(f[0]["fuente"]) == "A"  # nivel A antes que B
    por_tema = {x["tema"][:20]: x for x in f}
    assert por_tema["Tragedia en La Cocha"]["decision"].startswith("Ya publicada")
    assert por_tema["Chahla: 'Si estoy en"]["decision"].startswith("En espera")
    assert sum(x["decision"].startswith("Borrador") for x in f) <= 50
    # lo local va antes que lo nacional
    primero_nac = next(i for i, x in enumerate(f) if not x["local"] and x["decision"].startswith("Borrador"))
    assert all(x["local"] for x in f[:primero_nac] if x["decision"].startswith("Borrador"))


def test_parsear_google_news():
    xml = b"""<rss><channel><item><title>Alerta en Tucum\xc3\xa1n - La Gaceta</title>
    <link>https://news.google.com/x</link><pubDate>Mon, 14 Dec 2026 15:31:27 GMT</pubDate>
    <source url="https://www.lagaceta.com.ar">La Gaceta</source></item></channel></rss>"""
    [n] = recolectar.parsear_google_news(xml, "Tucumán")
    assert n["titulo"] == "Alerta en Tucumán" and n["medio"] == "La Gaceta"
    assert n["publicada"].startswith("2026-12-14T15:31:27")


def test_parsear_trends():
    xml = b"""<rss xmlns:ht="https://trends.google.com/trending/rss"><channel><item><title>aguinaldo</title>
    <ht:approx_traffic>200+</ht:approx_traffic><ht:news_item><ht:news_item_title>Cobran el aguinaldo</ht:news_item_title></ht:news_item>
    </item></channel></rss>"""
    [t] = recolectar.parsear_trends(xml)
    assert t == {"termino": "aguinaldo", "volumen": "200+", "noticias": ["Cobran el aguinaldo"]}


def test_pedidos_planilla_google():
    from seleccion import planilla_google as pg
    f = _ranking()
    reqs = pg.pedidos(123, f, {f[1]["tema"]: "Tomar"})
    filas = reqs[0]["updateCells"]["rows"]
    assert len(filas) == len(f) + 1
    assert [c["userEnteredValue"]["stringValue"] for c in filas[0]["values"]] == pg.COLUMNAS
    fila2 = filas[2]["values"]
    assert fila2[pg.COL_EDITOR]["userEnteredValue"]["stringValue"] == "Tomar"  # se conserva la marca
    assert fila2[6]["userEnteredFormat"]["textFormat"]["link"]["uri"] == f[1]["link"]
    formula = filas[1]["values"][1]["userEnteredValue"]["formulaValue"]
    assert "," not in formula and "." not in formula  # sirve en planillas en español
    validacion = next(r for r in reqs if "setDataValidation" in r)["setDataValidation"]
    assert validacion["range"]["startColumnIndex"] == pg.COL_EDITOR


def test_alerta_solo_en_fuente_c_queda_en_espera():
    notas = [{"id": 1, "titulo": "Cortes de tránsito", "medio": "Tucumán Despierta", "medio_url": "",
              "link": "https://x", "publicada": "2026-12-16T10:00:00+00:00", "busquedas": []}]
    tema = {"titulo_trabajo": "Cortes de tránsito", "seccion": "Sociedad", "ids": [1], "cercania": 10,
            "impacto": 7, "linea": 7, "gacetilla_sin_dato": False, "alerta_vigente": True,
            "ya_publicada": False, "dato_nuevo": False, "en_tendencia": False, "nota": ""}
    [f] = puntuar.armar_ranking([tema], notas, datetime(2026, 12, 16, 12, tzinfo=timezone.utc))
    assert f["decision"].startswith("En espera")
