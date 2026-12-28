"""Configuración de la redacción de borradores. Editar acá modelo, topes y WordPress."""

MODELO = "claude-opus-5-5"
ESFUERZO = "high"

# Tope de notas por corrida, para que una corrida no se vaya de costo si
# alguien marca "Tomar" en toda la lista. Lo que quede se redacta en la próxima.
TOPE_POR_CORRIDA = 15

# Búsquedas y lecturas web que puede hacer Claude por nota.
MAX_BUSQUEDAS = 6
MAX_LECTURAS = 8

# Pestaña de la planilla de Google donde quedan los textos.
PESTANA_BORRADORES = "Borradores"

# WordPress. Las notas son el tipo "noticia" de Pods (rest_base "noticias"), con
# las taxonomías "seccion" y "edicion" (una por día, slug DDMMAAAA). Revisado el
# 2026-12-28 en /wp-json/wp/v2/types y /wp-json/wp/v2/seccion.
WP_URL = "https://www.tucumannoticias.com.ar"
WP_TIPO = "noticias"         # rest_base del tipo de contenido
WP_ESTADO = "draft"          # borrador: lo publica el editor
# El tipo "noticia" no expone un campo de bajada por REST. Mientras no lo haga,
# la bajada va como primer párrafo en negrita y el editor la pasa a su lugar.
WP_CAMPO_BAJADA = None
# Sección de la selección -> id del término "seccion" en WordPress.
WP_SECCIONES: dict[str, int] = {
    "Política": 36, "Economía": 39, "Sociedad": 35, "Policiales": 40,
    "Deportes": 38, "Municipios": 1397, "Salud": 800, "Clima": 35,
    "Espectáculos": 375, "Opinión": 37,
}
