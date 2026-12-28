"""Carga una nota como borrador en WordPress por la API REST.

Usa una contraseña de aplicación del usuario de WordPress (secretos WP_USER y
WP_APP_PASSWORD). La nota queda en borrador: la publica un editor.
"""
from __future__ import annotations

import html
import os

import requests

from . import config


def configurado() -> bool:
    return bool(os.environ.get("WP_USER") and os.environ.get("WP_APP_PASSWORD"))


def _auth() -> tuple[str, str]:
    return os.environ["WP_USER"], os.environ["WP_APP_PASSWORD"].replace(" ", "")


def _url(ruta: str) -> str:
    return f"{os.environ.get('WP_URL', config.WP_URL).rstrip('/')}/wp-json/wp/v2/{ruta}"


def contenido(nota: dict) -> str:
    """Cuerpo para WordPress: la bajada (si no tiene campo propio), el texto y las fuentes."""
    fuentes = " · ".join(
        f'<a href="{html.escape(f["url"], quote=True)}">{html.escape(f["medio"])}</a>'
        for f in nota["fuentes"] if f.get("url"))
    pie = f"\n<p><strong>Fuentes:</strong> {fuentes}</p>" if fuentes else ""
    bajada = "" if config.WP_CAMPO_BAJADA else f"<p><strong>{html.escape(nota['bajada'])}</strong></p>\n"
    return bajada + nota["cuerpo_html"].strip() + pie


def datos_del_post(nota: dict, edicion: int | None = None) -> dict:
    datos = {"title": nota["titulo"], "content": contenido(nota), "status": config.WP_ESTADO}
    if config.WP_CAMPO_BAJADA:
        datos[config.WP_CAMPO_BAJADA] = nota["bajada"]
    seccion = config.WP_SECCIONES.get(nota["seccion"])
    if seccion:
        datos["seccion"] = [seccion]
    if edicion:
        datos["edicion"] = [edicion]
    return datos


def edicion_del_dia(fecha: str) -> int | None:
    """Id del término "edicion" del día (slug DDMMAAAA), si ya existe.
    Un Colaborador no puede crearlo: si falta, el editor lo asigna."""
    a, m, d = fecha.split("-")
    try:
        r = requests.get(_url("edicion"), params={"slug": f"{d}{m}{a}"}, timeout=30,
                         headers={"User-Agent": "tucuman-noticias-redaccion"})
        r.raise_for_status()
        terminos = r.json()
        return terminos[0]["id"] if terminos else None
    except (requests.RequestException, ValueError, KeyError):
        return None


def crear_borrador(nota: dict) -> str:
    """Crea el borrador y devuelve el link para editarlo."""
    edicion = edicion_del_dia(nota["fecha"]) if nota.get("fecha") else None
    r = requests.post(_url(config.WP_TIPO), json=datos_del_post(nota, edicion), auth=_auth(), timeout=60,
                      headers={"User-Agent": "tucuman-noticias-redaccion"})
    if r.status_code >= 400:
        raise RuntimeError(f"WordPress respondió {r.status_code}: {r.text[:300]}")
    post = r.json()
    base = os.environ.get("WP_URL", config.WP_URL).rstrip("/")
    return f"{base}/wp-admin/post.php?post={post['id']}&action=edit"
