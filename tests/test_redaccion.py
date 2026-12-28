from types import SimpleNamespace

from redaccion import __main__ as principal
from redaccion import config, planilla, redactar, wordpress

NOTA = {
    "titulo": "La Provincia confirmó el cronograma del aguinaldo para estatales",
    "bajada": "El pago comenzará el miércoles 16.",
    "cuerpo_html": "<p>Primer &amp; párrafo.</p><h3>Cronograma</h3><ul><li><strong>Miércoles 16:</strong> SI.PRO.SA.</li><li>Jueves 17: Seguridad.</li></ul><p>Cierre.</p>",
    "seccion": "Economía",
    "fuentes": [{"medio": "Comunicación Tucumán", "titulo": "Aguinaldo", "url": "https://www.comunicaciontucuman.gob.ar/x"}],
    "para_el_editor": ["Confirmar fechas."],
    "foto_sugerida": "",
}


def test_pedido_deja_afuera_medios_c():
    fila = {"tema": "Aguinaldo", "seccion": "Economía", "nota": "Publicar cronograma", "decision": "Borrador"}
    notas = [{"titulo": "A", "medio": "La Gaceta", "link": "https://a"},
             {"titulo": "B", "medio": "Enterate Noticias", "link": "https://b"}]
    texto = redactar.armar_pedido(fila, notas, "2026-12-16")
    assert "https://a" in texto and "https://b" not in texto
    assert "Enterate Noticias, que no se usan" in texto


def test_html_a_texto():
    t = planilla.html_a_texto(NOTA["cuerpo_html"])
    assert t == "Primer & párrafo.\n\nCronograma\n\n• Miércoles 16: SI.PRO.SA.\n• Jueves 17: Seguridad.\n\nCierre."


def test_post_de_wordpress():
    d = wordpress.datos_del_post(NOTA, edicion=3178)
    assert d["status"] == "draft" and d["seccion"] == [39] and d["edicion"] == [3178]
    assert d["content"].startswith("<p><strong>El pago comenzará el miércoles 16.</strong></p>")
    assert d["content"].endswith('<p><strong>Fuentes:</strong> <a href="https://www.comunicaciontucuman.gob.ar/x">Comunicación Tucumán</a></p>')


def test_slug():
    assert principal.slug("Aguinaldo: ¿cuándo cobran?") == "aguinaldo-cuando-cobran"


class Falso:
    """Cliente que primero pausa el turno y después entrega la nota."""
    def __init__(self):
        self.llamadas = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self.stream))

    def stream(self, **kw):
        self.llamadas.append(kw)
        if len(self.llamadas) == 1:
            resp = SimpleNamespace(stop_reason="pause_turn", content=[SimpleNamespace(type="text", text="buscando")])
        else:
            resp = SimpleNamespace(stop_reason="tool_use", content=[
                SimpleNamespace(type="tool_use", name="entregar_nota", input=NOTA)])
        ctx = SimpleNamespace(get_final_message=lambda: resp)
        return _Ctx(ctx)


class _Ctx:
    def __init__(self, c): self.c = c
    def __enter__(self): return self.c
    def __exit__(self, *a): return False


def test_redactar_sigue_tras_pause_turn():
    c = Falso()
    nota = redactar.redactar({"tema": "Aguinaldo", "seccion": "Economía"}, [], "2026-12-16", client=c)
    assert nota["titulo"] == NOTA["titulo"]
    assert len(c.llamadas) == 2
    assert c.llamadas[1]["messages"][-1]["role"] == "assistant"
    assert c.llamadas[0]["model"] == config.MODELO


def test_dias_a_procesar(tmp_path):
    for d in ["2026-12-25", "2026-12-26", "2026-12-27"]:
        (tmp_path / d).mkdir()
        (tmp_path / d / f"seleccion-{d}.json").write_text("[]")
    (tmp_path / "2026-12-29").mkdir()  # sin selección
    assert principal.dias_a_procesar(tmp_path, "2026-12-28") == ["2026-12-26", "2026-12-27"]
    assert principal.dias_a_procesar(tmp_path, "2026-12-26") == ["2026-12-25", "2026-12-26"]
