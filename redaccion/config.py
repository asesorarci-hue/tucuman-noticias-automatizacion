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

# WordPress. El sitio guarda las notas en un tipo propio de Pods ("noticia").
# Hace falta que el tipo y sus campos tengan activada la API REST en Pods,
# y que Wordfence permita contraseñas de aplicación.
WP_URL = "https://www.tucumannoticias.com.ar"
WP_TIPO = "noticia"          # rest_base del tipo de contenido
WP_ESTADO = "draft"          # borrador: lo publica el editor
WP_CAMPO_BAJADA = None       # nombre del campo de Pods para la bajada; None = extracto
WP_CAMPO_SECCION = None      # nombre del campo de Pods para la sección; None = no se asigna
# Sección (como la usa la selección) -> id de la sección en WordPress.
# Se completa cuando Pods exponga el campo. Ej.: {"Política": 189583}
WP_SECCIONES: dict[str, int] = {}
