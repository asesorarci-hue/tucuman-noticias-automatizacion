# Tucumán Noticias: automatización

Herramientas para la redacción de Tucumán Noticias. Incluye la **selección diaria** y la **redacción de borradores**. La selección junta las noticias de las últimas 24 horas, las agrupa por tema, las puntúa con el Índice de Relevancia Tucumán (IRT) y deja una planilla con hasta 50 temas para que los editores decidan qué redactar. Más adelante se suman las piezas para redes.

## Cómo funciona la selección

1. **Recolecta** (`seleccion/recolectar.py`)
   - Google News: varias búsquedas de las últimas 24 horas (las búsquedas se editan en `seleccion/config.py`).
   - Google Trends: búsquedas en aumento en Tucumán y en el país.
   - La portada de tucumannoticias.com.ar, para saber qué ya se publicó.
2. **Agrupa y puntúa** (`seleccion/puntuar.py`)
   - Claude junta las notas del mismo hecho y puntúa tres criterios: cercanía, impacto y ajuste a la línea. También marca gacetillas, alertas, temas ya publicados y temas en tendencia.
   - El código calcula el resto con las reglas acordadas: actualidad, tracción, hueco editorial, el IRT y la decisión.
3. **Escribe** (`seleccion/salida.py`): deja en `salidas/AAAA-MM-DD/` una planilla `.xlsx`, un `.csv` y un `.json` para los pasos siguientes.
4. **Publica** (`seleccion/planilla_google.py`): agrega a la planilla de Google de la redacción una pestaña con la fecha del día. Los editores marcan cada tema en la columna **Editor**: Tomar, Combinar, Chequear o Descartar. Solo los temas marcados **Tomar** pasan a la redacción de borradores. Si la selección se vuelve a correr el mismo día, la pestaña se rehace y se conservan las marcas.

## Reglas del índice

IRT = 10 × (0,25 Cercanía + 0,25 Impacto + 0,15 Actualidad + 0,20 Tracción + 0,10 Hueco editorial + 0,05 Ajuste a la línea)

- Una alerta vigente (SMN, cortes de servicio) pasa directo a borrador.
- Una gacetilla sin dato nuevo tiene impacto máximo de 4.
- Primero entran los temas de Tucumán con 60 puntos o más. Lo nacional entra solo si queda cupo. El cupo es de 50 por día.
- Niveles de medios: A (La Gaceta, Los Primeros, organismos oficiales) y B (el resto) suman tracción. C (Enterate Noticias, Tucumán Despierta, Contexto) no suma y no sirve de fuente: si un tema solo aparece ahí, queda en espera.
- Tracción: 1 a 2 medios suman 1 punto, 3 a 5 medios suman 3 y 6 o más suman 5. La tendencia en Google Trends suma 2 y el tope es 10.

Las listas de medios, los pesos, el piso y el cupo se cambian en `seleccion/config.py`.

## Planilla de Google

Se configura una sola vez:

1. En [Google Cloud Console](https://console.cloud.google.com/) creá un proyecto y activá **Google Sheets API**.
2. En *IAM y administración → Cuentas de servicio*, creá una cuenta de servicio. En su pestaña *Claves*, agregá una clave de tipo JSON y descargala.
3. Creá la planilla en Google Drive y compartila como **Editor** con el mail de la cuenta de servicio (termina en `iam.gserviceaccount.com`). Compartila también con los editores.
4. En el repositorio, en Settings → Secrets and variables → Actions, cargá dos secretos:
   - `GOOGLE_SERVICE_ACCOUNT_JSON`: el contenido completo del archivo JSON.
   - `GOOGLE_SHEET_ID`: el id de la planilla, que es lo que va entre `/d/` y `/edit` en su link.

Sin esos secretos la selección corre igual y deja solo los archivos en `salidas/`.

## Corrida automática

El workflow `.github/workflows/seleccion-diaria.yml` corre todos los días temprano en los servidores de GitHub. Como GitHub atrasa las tareas programadas, tiene cuatro horarios entre las 6:17 y las 7:47 (hora de Tucumán): el primero que arranca hace la selección y los demás no hacen nada. También se puede correr a mano desde la pestaña **Actions**, con **Run workflow**. Necesita el secreto `ANTHROPIC_API_KEY` en Settings → Secrets and variables → Actions.

## Redacción de borradores

El workflow `.github/workflows/redaccion-borradores.yml` corre cada hora, de 8:15 a 20:15 (hora de Tucumán). Toma los temas que los editores marcaron **Tomar** en las pestañas de hoy y del día anterior y, para cada uno que todavía no se redactó:

1. Claude busca y lee las notas originales en la web (no usa a Enterate Noticias, Tucumán Despierta ni Contexto) y redacta la nota con la guía de estilo del sitio: título, bajada, cuerpo, sección, fuentes citadas en el texto, avisos para el editor y foto sugerida. Si no encuentra una fuente confiable, no la redacta y lo avisa.
2. Guarda la nota en `salidas/AAAA-MM-DD/borradores/`.
3. Si WordPress está conectado, la carga como **borrador** (la publica un editor).
4. Agrega un renglón en la pestaña **Borradores** de la planilla con el texto, las fuentes, los avisos y el link al borrador.

Hasta 15 notas por corrida (`redaccion/config.py`); lo que quede sale en la corrida siguiente. Un tema ya redactado no se vuelve a redactar. Se puede correr a mano desde **Actions → Redacción de borradores → Run workflow**, con una fecha opcional.

### Conectar WordPress

Las notas del sitio son el tipo `noticia` de Pods (`/wp-json/wp/v2/noticias`), con las taxonomías `seccion` y `edicion` (una edición por día, con slug `DDMMAAAA`). El borrador se crea con su sección y, si ya existe, la edición del día; un Colaborador no puede crear la edición, así que si falta la asigna el editor. El tipo no expone un campo de bajada por REST: la bajada va como primer párrafo en negrita y el editor la pasa a su lugar.

Para conectarlo, en el perfil del usuario de WordPress de la automatización (rol Colaborador) se crea una contraseña de aplicación y se cargan en el repositorio los secretos `WP_USER` (el nombre de usuario) y `WP_APP_PASSWORD` (la contraseña de aplicación). Los ids de las secciones están en `redaccion/config.py` (`WP_SECCIONES`). Sin WordPress conectado, los textos quedan igual en la planilla. Cuando se conecta, la corrida siguiente sube los textos del día que faltaban.

## Correr localmente

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # o: ant auth login
python -m seleccion                 # deja todo en salidas/
python -m pytest -q tests           # pruebas
python -m redaccion --sin-planilla --tema "texto exacto del tema"   # redactar un tema de hoy
```

Para probar sin red ni Claude, con los datos del 14/12/2026:

```bash
python -m seleccion --datos tests/datos/candidatas-2026-12-14.json --temas tests/datos/temas-2026-12-14.json --salida /tmp/prueba
```
