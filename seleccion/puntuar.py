"""Agrupa las notas por tema, las puntúa con el IRT y arma el ranking del día.

Claude agrupa y asigna los criterios de juicio (cercanía, impacto, ajuste a la
línea, gacetilla, alerta, ya publicada, tendencia). Actualidad, tracción, hueco
editorial, el puntaje y la decisión se calculan acá, con las reglas acordadas.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta

import anthropic

from . import config

SECCIONES = ["Política", "Economía", "Sociedad", "Policiales", "Deportes",
             "Municipios", "Salud", "Clima", "Espectáculos", "Opinión"]

ESQUEMA = {
    "type": "object",
    "properties": {
        "temas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "titulo_trabajo": {"type": "string"},
                    "seccion": {"type": "string", "enum": SECCIONES},
                    "ids": {"type": "array", "items": {"type": "integer"}},
                    "cercania": {"type": "integer"},
                    "impacto": {"type": "integer"},
                    "linea": {"type": "integer"},
                    "gacetilla_sin_dato": {"type": "boolean"},
                    "alerta_vigente": {"type": "boolean"},
                    "ya_publicada": {"type": "boolean"},
                    "dato_nuevo": {"type": "boolean"},
                    "en_tendencia": {"type": "boolean"},
                    "nota": {"type": "string"},
                },
                "required": ["titulo_trabajo", "seccion", "ids", "cercania", "impacto", "linea",
                             "gacetilla_sin_dato", "alerta_vigente", "ya_publicada", "dato_nuevo",
                             "en_tendencia", "nota"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["temas"],
    "additionalProperties": False,
}

SISTEMA = """Sos editor de Tucumán Noticias, una agencia de noticias de Tucumán, Argentina. \
Cada mañana recibís las notas publicadas en las últimas 24 horas por otros medios y armás \
la lista de temas para que los editores decidan qué redactar.

Tu tarea: agrupar las notas que cuentan el mismo hecho en un tema y puntuar cada tema.

Agrupación:
- Un tema es un hecho o una noticia concreta. Notas del mismo hecho con títulos distintos van juntas.
- Dejá afuera lo que no le interesa a un lector tucumano: resultados de quiniela, notas de otras \
provincias sin vínculo con Tucumán, fútbol europeo, farándula sin relación local, publicidad.
- Conservá los temas nacionales que afectan a los tucumanos (economía, medidas del Gobierno \
nacional, servicios masivos).

Criterios (0 a 10):
- cercania: Gran San Miguel de Tucumán 10 · interior de Tucumán 9 · NOA 6 · nacional con efecto \
directo en Tucumán 5 a 7 · nacional sin vínculo 2 a 3 · internacional 1.
- impacto en la vida del lector: alerta o riesgo en curso 10 · sueldos, precios, trámites 8 a 9 · \
obras o servicios futuros 5 a 7 · institucional 3 a 4 · entretenimiento 1 a 2.
- linea (encaje con las secciones del sitio): Política, Economía, Sociedad, Policiales, Deportes y \
Municipios alto (7 a 10) · curiosidades y farándula nacional bajo (2 a 5).

Marcas:
- gacetilla_sin_dato: comunicado oficial sin dato nuevo (un acto, una recorrida, una reunión).
- alerta_vigente: solo una alerta meteorológica del SMN, un corte imprevisto de luz, agua o gas, o una emergencia en curso (incendio, inundación, evacuación) que rige hoy. NO son alertas: fechas de cobro, cortes de tránsito programados por obras, vencimientos, anuncios ni pronósticos sin alerta.
- ya_publicada: el sitio ya tiene el tema en su portada (te paso los títulos). dato_nuevo: si ya \
está publicada pero hoy hay un dato nuevo que justifica actualizarla.
- en_tendencia: el tema coincide con una búsqueda en aumento de Google Trends en Tucumán.
- nota: una línea útil para el editor (qué chequear, con qué combinar). Puede quedar vacía.

titulo_trabajo: una frase clara que resuma el hecho, en español rioplatense, sin clickbait.
Respondé solo con el JSON pedido."""


def _hora_local(iso: str) -> str:
    return (datetime.fromisoformat(iso) - timedelta(hours=3)).strftime("%d/%m %H:%M")


def armar_pedido(datos: dict) -> str:
    lineas = [f"{n['id']} | {_hora_local(n['publicada'])} | {n['medio']} | {n['titulo']}" for n in datos["notas"]]
    tr = datos["trends"].get("AR-T", [])
    trends = "\n".join(f"- {t['termino']} ({t['volumen']})" for t in tr) or "(sin datos)"
    portada = "\n".join(f"- {t}" for t in datos["portada"]) or "(no se pudo leer la portada)"
    return (f"Tendencias de Google en Tucumán (últimas 24 h):\n{trends}\n\n"
            f"Títulos en la portada de Tucumán Noticias:\n{portada}\n\n"
            f"Notas (id | hora de Tucumán | medio | título):\n" + "\n".join(lineas))


def agrupar_con_claude(datos: dict, client: anthropic.Anthropic | None = None) -> list[dict]:
    client = client or anthropic.Anthropic()
    with client.beta.messages.stream(
        model=config.MODELO,
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": ESQUEMA}},
        system=SISTEMA,
        messages=[{"role": "user", "content": armar_pedido(datos)}],
    ) as stream:
        resp = stream.get_final_message()
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"El modelo no respondió: {resp.stop_details}")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("La respuesta quedó cortada (max_tokens).")
    texto = next(b.text for b in resp.content if b.type == "text")
    return json.loads(texto)["temas"]


# ---------- Reglas del índice (sin modelo) ----------

def nivel(medio: str) -> str:
    if medio in config.NIVEL_A:
        return "A"
    if medio in config.NIVEL_C:
        return "C"
    return "B"


def actualidad(horas: float) -> int:
    if horas < 3: return 10
    if horas < 12: return 8
    if horas < 24: return 6
    if horas < 48: return 3
    return 1


def traccion(medios_ab: int, en_tendencia: bool, en_mas_leidas: bool = False) -> int:
    if medios_ab >= 6: t = 5
    elif medios_ab >= 3: t = 3
    elif medios_ab >= 1: t = 1
    else: t = 0
    t += 2 if en_tendencia else 0
    t += 3 if en_mas_leidas else 0
    return min(t, 10)


def hueco(ya_publicada: bool, dato_nuevo: bool) -> int:
    if not ya_publicada: return 10
    return 5 if dato_nuevo else 0


def irt(c, i, a, t, h, l) -> int:
    p = config.PESOS
    v = 10 * (p["C"]*c + p["I"]*i + p["A"]*a + p["T"]*t + p["H"]*h + p["L"]*l)
    return int(v + 0.5)  # redondeo como la planilla (mitades hacia arriba)


def armar_ranking(temas: list[dict], notas: list[dict], ahora: datetime | None = None) -> list[dict]:
    ahora = ahora or datetime.now(timezone.utc)
    por_id = {n["id"]: n for n in notas}
    filas = []
    for t in temas:
        ns = [por_id[i] for i in t["ids"] if i in por_id]
        if not ns:
            continue
        medios = []
        for n in sorted(ns, key=lambda n: n["publicada"]):
            if n["medio"] not in [m["medio"] for m in medios]:
                medios.append(n)
        ab = [m for m in medios if nivel(m["medio"]) != "C"]
        primero = min(datetime.fromisoformat(n["publicada"]) for n in ns)
        horas = (ahora - primero).total_seconds() / 3600
        imp = min(t["impacto"], config.TOPE_IMPACTO_GACETILLA) if t["gacetilla_sin_dato"] else t["impacto"]
        C, I, L = t["cercania"], imp, t["linea"]
        A = actualidad(horas)
        T = traccion(len(ab), t["en_tendencia"])
        H = hueco(t["ya_publicada"], t["dato_nuevo"])
        fuente = (sorted(ab, key=lambda m: nivel(m["medio"]) != "A") or medios)[0]
        filas.append({
            "tema": t["titulo_trabajo"], "seccion": t["seccion"],
            "C": C, "I": I, "A": A, "T": T, "H": H, "L": L, "IRT": irt(C, I, A, T, H, L),
            "local": C >= 9, "alerta": t["alerta_vigente"], "publicada": t["ya_publicada"] and not t["dato_nuevo"],
            "solo_c": not ab, "fuente_unica_b": len(ab) == 1 and nivel(ab[0]["medio"]) == "B",
            "fuente": fuente["medio"], "link": fuente["link"], "medios_ab": len(ab),
            "todas": ", ".join(m["medio"] + (" (C)" if nivel(m["medio"]) == "C" else "") for m in medios),
            "primer_reporte": primero.isoformat(), "nota": t["nota"],
        })
    return decidir(filas)


def decidir(filas: list[dict]) -> list[dict]:
    def clave(f):
        grupo = 0 if (f["alerta"] and not f["solo_c"]) else 1 if (f["local"] and not f["publicada"] and not f["solo_c"]) \
            else 2 if not (f["publicada"] or f["solo_c"]) else 3
        return (grupo, -f["IRT"])
    filas.sort(key=clave)
    cupo = config.CUPO
    for n, f in enumerate(filas, 1):
        f["n"] = n
        # El filtro de fuentes va primero: una alerta que solo publicó un medio
        # de nivel C espera a que la confirme un medio A o B.
        if f["solo_c"]:
            d = "En espera: solo fuente de baja confiabilidad"
        elif f["alerta"]:
            d = "Borrador ya (regla de alerta)"
        elif f["publicada"]:
            d = "Ya publicada: actualizar si hay dato nuevo"
        elif f["IRT"] < config.PISO:
            d = "Debajo del piso: descartar"
        elif cupo <= 0:
            d = "Sin cupo: queda en cola"
        else:
            d = "Borrador" if f["local"] else "Borrador si queda cupo (no es de Tucumán)"
        if d.startswith("Borrador"):
            cupo -= 1
            if f["fuente_unica_b"]:
                d += " · chequear: fuente única"
        f["decision"] = d
    return filas
