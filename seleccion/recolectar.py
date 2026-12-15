"""Junta candidatas: Google News, Google Trends y la portada del sitio."""
from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from . import config

UA = "Mozilla/5.0 (compatible; seleccion-tucuman-noticias/1.0)"
NS_HT = "{https://trends.google.com/trending/rss}"


@dataclass
class Nota:
    id: int
    titulo: str
    medio: str
    medio_url: str
    link: str
    publicada: str  # ISO UTC
    busquedas: list[str]

    def dict(self):
        return asdict(self)


def _get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _limpiar_titulo(titulo: str, medio: str) -> str:
    sufijo = f" - {medio}"
    return titulo[: -len(sufijo)] if medio and titulo.endswith(sufijo) else titulo


def parsear_google_news(xml: bytes, busqueda: str) -> list[dict]:
    out = []
    for it in ET.fromstring(xml).iter("item"):
        src = it.find("source")
        medio = (src.text or "").strip() if src is not None else ""
        fecha = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
        out.append({
            "titulo": _limpiar_titulo(html.unescape(it.findtext("title") or ""), medio),
            "medio": medio,
            "medio_url": src.get("url", "") if src is not None else "",
            "link": it.findtext("link") or "",
            "publicada": fecha.isoformat(),
            "busqueda": busqueda,
        })
    return out


def google_news(busquedas=None) -> list[Nota]:
    por_link: dict[str, Nota] = {}
    for b in busquedas or config.BUSQUEDAS_GOOGLE_NEWS:
        q = urllib.parse.quote(f"{b} when:1d")
        url = f"https://news.google.com/rss/search?q={q}&hl=es-419&gl=AR&ceid=AR:es-419"
        for x in parsear_google_news(_get(url), b):
            if x["link"] in por_link:
                por_link[x["link"]].busquedas.append(b)
                continue
            por_link[x["link"]] = Nota(0, x["titulo"], x["medio"], x["medio_url"], x["link"], x["publicada"], [b])
    notas = sorted(por_link.values(), key=lambda n: n.publicada, reverse=True)
    for i, n in enumerate(notas):
        n.id = i
    return notas


def parsear_trends(xml: bytes) -> list[dict]:
    out = []
    for it in ET.fromstring(xml).iter("item"):
        out.append({
            "termino": it.findtext("title") or "",
            "volumen": it.findtext(f"{NS_HT}approx_traffic") or "",
            "noticias": [t.text for t in it.iter(f"{NS_HT}news_item_title") if t.text],
        })
    return out


def google_trends() -> dict[str, list[dict]]:
    res = {}
    for geo in config.TRENDS_GEOS:
        try:
            res[geo] = parsear_trends(_get(f"https://trends.google.com/trending/rss?geo={geo}"))
        except Exception as e:  # Trends no es crítico: seguimos sin esa señal.
            print(f"[aviso] Google Trends {geo}: {e}")
            res[geo] = []
    return res


def portada_sitio() -> list[str]:
    """Títulos de las notas en la portada del sitio. Vacío si no se pudo leer."""
    try:
        page = _get(config.PORTADA_SITIO).decode("utf-8", "replace")
    except Exception as e:
        print(f"[aviso] portada del sitio: {e}")
        return []
    titulos = []
    for m in re.finditer(r'<a[^>]+href="[^"]*/noticia/[^"]*"[^>]*>(.*?)</a>', page, re.S):
        t = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
        t = re.sub(r"\s+", " ", t).strip()
        if len(t) > 25 and t not in titulos:
            titulos.append(t)
    return titulos


def recolectar() -> dict:
    notas = google_news()
    return {
        "generado": datetime.now(timezone.utc).isoformat(),
        "notas": [n.dict() for n in notas],
        "trends": google_trends(),
        "portada": portada_sitio(),
    }
