"""Configuración de la selección diaria. Editar acá fuentes, niveles y reglas."""

# Búsquedas en Google News (últimas 24 h). Se agregan " when:1d" al correr.
BUSQUEDAS_GOOGLE_NEWS = [
    "Tucumán",
    "Tucumán Jaldo",
    "Tucumán Chahla OR intendente",
    "Tucumán policiales",
    "Tucumán economía OR salarios OR precios",
    'Atlético Tucumán OR "San Martín de Tucumán"',
    "Tucumán lluvias OR alerta OR SMN",
    "Tucumán salud OR hospital",
    "Tucumán Legislatura OR Concejo",
    "Yerba Buena OR Tafí Viejo OR Banda del Río Salí OR Concepción OR Famaillá",
    "Monteros OR Aguilares OR Simoca OR Lules OR Tafí del Valle",
    "Tucumán Milei OR Nación",
    "Tucumán educación OR escuelas",
    "tucumano OR tucumana",
]

# Tendencias de Google: región Tucumán y país.
TRENDS_GEOS = ["AR-T", "AR"]

# Portada del sitio, para saber qué ya se publicó (criterio H).
PORTADA_SITIO = "https://www.tucumannoticias.com.ar/"
NOMBRE_SITIO = "Tucumán Noticias"

# Niveles de confiabilidad (decisión de Santi, 2026-12-14).
NIVEL_A = {
    "La Gaceta", "laGacetaOnline", "Los Primeros TV", "Los Primeros",
    "Comunicación Tucumán", "Ministerio de Salud Pública de Tucumán",
    "Ciudad San Miguel de Tucumán", "Poder Judicial de Tucumán",
    "Municipalidad de Tafí Viejo", "Legislatura de Tucumán",
}
NIVEL_C = {"Enterate Noticias", "Tucumán Despierta", "Contexto Tucumán", "Contexto"}

# Reglas del índice.
PESOS = {"C": 0.25, "I": 0.25, "A": 0.15, "T": 0.20, "H": 0.10, "L": 0.05}
PISO = 60
CUPO = 50
TOPE_IMPACTO_GACETILLA = 4

# Modelo para agrupar y puntuar.
MODELO = "claude-opus-5-5"
