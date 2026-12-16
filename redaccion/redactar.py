"""Redacta un tema de la selección con el estilo de Tucumán Noticias.

Claude busca y lee las notas originales en la web, redacta la nota y la entrega
con la herramienta `entregar_nota`. El texto queda para que un editor lo revise.
"""
from __future__ import annotations

import anthropic

from seleccion import config as config_seleccion

from . import config

SIN_FUENTE = "Sin fuente confiable"

SECCIONES = ["Política", "Economía", "Sociedad", "Policiales", "Deportes",
             "Municipios", "Salud", "Clima", "Espectáculos", "Opinión"]

GUIA = """Sos redactor de Tucumán Noticias, una agencia de noticias de Tucumán, Argentina. \
Un editor eligió un tema de la lista del día y te pide la nota. La nota queda como borrador: \
un editor la revisa y decide si se publica.

Cómo trabajar:
1. Buscá y leé las notas originales del tema con web_search y web_fetch. Los links de \
news.google.com suelen no abrirse: buscá el título y el medio para llegar a la nota original. \
Preferí fuentes oficiales (comunicaciontucuman.gob.ar, ministerios, municipios, Poder Judicial) \
y medios de referencia (La Gaceta, Los Primeros TV). Si no hay comunicado oficial, buscá al menos \
dos fuentes independientes.
2. No uses como fuente a Enterate Noticias, Tucumán Despierta ni Contexto (Contexto Tucumán). \
Un dato que solo dan ellos no entra en la nota; anotalo en para_el_editor.
3. Escribí solo lo que dicen las fuentes. No inventes datos, nombres, cifras ni citas. \
Lo no confirmado va en condicional. Si las fuentes se contradicen, seguí la más confiable \
y avisalo en para_el_editor.
4. Si no encontrás ninguna fuente confiable que confirme el hecho, no lo redactes: entregá \
la nota con titulo "Sin fuente confiable", bajada y cuerpo_html vacíos, y explicá en \
para_el_editor qué buscaste.
5. Cuando termines, llamá a entregar_nota una sola vez con la nota completa.

Estilo del sitio:
- Nota informativa, tercera persona, tono neutral e institucional, sin adjetivos de valoración \
propios. Los elogios solo dentro de citas. Sin firma. El texto no se dirige al lector.
- Título: 10 a 20 palabras, oración completa con verbo en pasado, sujeto claro y lugar o cifra. \
Sin signos de pregunta ni exclamación. Para temas nacionales: "Tema: hecho".
- Bajada: una o dos oraciones, 20 a 45 palabras, con un dato que el título no tiene. Cierra con punto.
- Primer párrafo: 40 a 60 palabras con quién, qué, dónde y cuándo; cargo y nombre completo la \
primera vez.
- Cuerpo: párrafos de una a tres oraciones. Entre 120 palabras (breve) y 500 (nota completa). \
Desde unas 250 palabras, un intertítulo cada tres a cinco párrafos (frase nominal corta, sin punto).
- Citas con comillas tipográficas “”, con verbo de atribución variado (expresó, afirmó, sostuvo, \
señaló, manifestó).
- Toda cifra o dato no propio lleva su fuente en la frase.
- Citá siempre la fuente en el cuerpo ("según informó el Ministerio de Salud", "en diálogo con \
Los Primeros TV"), también cuando es una gacetilla oficial.
- Cierre sin conclusión ni opinión: el último dato, el próximo paso o una recomendación práctica.
- Cargos en minúscula ("el gobernador"). "Provincia" y "Capital" en mayúscula cuando nombran al \
gobierno o al municipio. Después de la primera mención, sinónimos de cargo ("el mandatario provincial").
- Números con punto de miles (18.151.396) y coma decimal (2,72 %). Horas como "las 15:55".
- Fechas relativas cerca del hecho ("este martes", "anoche"); fecha con número en cronogramas.
- Siglas desarrolladas la primera vez: Centro de Operaciones y Monitoreo (COM).
- Una lista con viñetas solo para cronogramas o listados largos.

Formato del cuerpo: HTML simple. Solo <p>, <h3> para intertítulos, <ul><li> y <strong>. \
Sin título ni bajada dentro del cuerpo."""

HERRAMIENTA = {
    "name": "entregar_nota",
    "description": "Entrega la nota terminada. Llamala una sola vez, al final, con la nota completa.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "titulo": {"type": "string"},
            "bajada": {"type": "string"},
            "cuerpo_html": {"type": "string", "description": "Cuerpo en HTML simple (<p>, <h3>, <ul><li>, <strong>)."},
            "seccion": {"type": "string", "enum": SECCIONES},
            "fuentes": {
                "type": "array",
                "description": "Notas que se usaron, con el link a la nota original (no a news.google.com).",
                "items": {
                    "type": "object",
                    "properties": {"medio": {"type": "string"}, "titulo": {"type": "string"},
                                   "url": {"type": "string"}},
                    "required": ["medio", "titulo", "url"],
                    "additionalProperties": False,
                },
            },
            "para_el_editor": {
                "type": "array", "items": {"type": "string"},
                "description": "Qué chequear antes de publicar: contradicciones, datos sin confirmar, datos que faltan.",
            },
            "foto_sugerida": {"type": "string"},
        },
        "required": ["titulo", "bajada", "cuerpo_html", "seccion", "fuentes", "para_el_editor", "foto_sugerida"],
        "additionalProperties": False,
    },
}


def herramientas() -> list[dict]:
    return [
        {"type": "web_search_20260318", "name": "web_search", "max_uses": config.MAX_BUSQUEDAS,
         "user_location": {"type": "approximate", "city": "San Miguel de Tucumán",
                           "region": "Tucumán", "country": "AR", "timezone": "America/Argentina/Tucuman"}},
        {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": config.MAX_LECTURAS},
        HERRAMIENTA,
    ]


def armar_pedido(fila: dict, notas: list[dict], fecha: str) -> str:
    """Texto que recibe Claude: el tema, lo que anotó la selección y las notas que lo cubren."""
    lineas = [f"Fecha de hoy: {fecha}.", "",
              f"Tema: {fila['tema']}",
              f"Sección sugerida: {fila.get('seccion', '')}"]
    if fila.get("nota"):
        lineas.append(f"Indicación de la selección: {fila['nota']}")
    if fila.get("decision"):
        lineas.append(f"Decisión de la selección: {fila['decision']}")
    lineas += ["", "Notas de otros medios sobre este tema (título, medio, hora UTC, link):"]
    for n in notas:
        if n["medio"] in config_seleccion.NIVEL_C:
            continue
        lineas.append(f"- {n['titulo']} | {n['medio']} ({n.get('medio_url', '')}) | {n.get('publicada', '')} | {n['link']}")
    solo_c = [n["medio"] for n in notas if n["medio"] in config_seleccion.NIVEL_C]
    if solo_c:
        lineas.append(f"(También lo cubrieron {', '.join(sorted(set(solo_c)))}, que no se usan como fuente.)")
    return "\n".join(lineas)


def redactar(fila: dict, notas: list[dict], fecha: str, client: anthropic.Anthropic | None = None) -> dict:
    """Devuelve la nota como dict con las claves de `entregar_nota`."""
    client = client or anthropic.Anthropic()
    mensajes: list[dict] = [{"role": "user", "content": armar_pedido(fila, notas, fecha)}]
    for _ in range(6):  # pause_turn: el servidor corta turnos largos de búsqueda
        with client.beta.messages.stream(
            model=config.MODELO,
            max_tokens=32000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            thinking={"type": "adaptive"},
            output_config={"effort": config.ESFUERZO},
            system=GUIA,
            tools=herramientas(),
            messages=mensajes,
        ) as stream:
            resp = stream.get_final_message()
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"El modelo no respondió: {resp.stop_details}")
        for b in resp.content:
            if b.type == "tool_use" and b.name == "entregar_nota":
                return dict(b.input)
        if resp.stop_reason == "pause_turn":
            mensajes.append({"role": "assistant", "content": resp.content})
            continue
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("La respuesta quedó cortada (max_tokens).")
        # Terminó sin entregar: se lo pedimos una vez más.
        mensajes.append({"role": "assistant", "content": resp.content})
        mensajes.append({"role": "user", "content": "Entregá la nota con la herramienta entregar_nota."})
    raise RuntimeError("Claude no entregó la nota.")
