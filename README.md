# Tucumán Noticias: automatización

Herramientas para la redacción de Tucumán Noticias. Hoy incluye la **selección diaria**: junta las noticias de las últimas 24 horas, las agrupa por tema, las puntúa con el Índice de Relevancia Tucumán (IRT) y deja una planilla con hasta 50 temas para que los editores decidan qué redactar. Más adelante se suman la carga de borradores en WordPress y las piezas para redes.

## Cómo funciona la selección

1. **Recolecta** (`seleccion/recolectar.py`)
   - Google News: varias búsquedas de las últimas 24 horas (las búsquedas se editan en `seleccion/config.py`).
   - Google Trends: búsquedas en aumento en Tucumán y en el país.
   - La portada de tucumannoticias.com.ar, para saber qué ya se publicó.
2. **Agrupa y puntúa** (`seleccion/puntuar.py`)
   - Claude junta las notas del mismo hecho y puntúa tres criterios: cercanía, impacto y ajuste a la línea. También marca gacetillas, alertas, temas ya publicados y temas en tendencia.
   - El código calcula el resto con las reglas acordadas: actualidad, tracción, hueco editorial, el IRT y la decisión.
3. **Escribe** (`seleccion/salida.py`): deja en `salidas/AAAA-MM-DD/` una planilla `.xlsx` con la columna Editor (Tomar, Combinar, Chequear, Descartar), más `.csv` y `.json` para los pasos siguientes.

## Reglas del índice

IRT = 10 × (0,25 Cercanía + 0,25 Impacto + 0,15 Actualidad + 0,20 Tracción + 0,10 Hueco editorial + 0,05 Ajuste a la línea)

- Una alerta vigente (SMN, cortes de servicio) pasa directo a borrador.
- Una gacetilla sin dato nuevo tiene impacto máximo de 4.
- Primero entran los temas de Tucumán con 60 puntos o más. Lo nacional entra solo si queda cupo. El cupo es de 50 por día.
- Niveles de medios: A (La Gaceta, Los Primeros, organismos oficiales) y B (el resto) suman tracción. C (Enterate Noticias, Tucumán Despierta, Contexto) no suma y no sirve de fuente: si un tema solo aparece ahí, queda en espera.
- Tracción: 1 a 2 medios suman 1 punto, 3 a 5 medios suman 3 y 6 o más suman 5. La tendencia en Google Trends suma 2 y el tope es 10.

Las listas de medios, los pesos, el piso y el cupo se cambian en `seleccion/config.py`.

## Corrida automática

El workflow `.github/workflows/seleccion-diaria.yml` corre todos los días a las 7:00 (hora de Tucumán) en los servidores de GitHub. También se puede correr a mano desde la pestaña **Actions**, con **Run workflow**. Necesita el secreto `ANTHROPIC_API_KEY` en Settings → Secrets and variables → Actions.

## Correr localmente

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # o: ant auth login
python -m seleccion                 # deja todo en salidas/
python -m pytest -q tests           # pruebas de las reglas
```

Para probar sin red ni Claude, con los datos del 14/12/2026:

```bash
python -m seleccion --datos tests/datos/candidatas-2026-12-14.json --temas tests/datos/temas-2026-12-14.json --salida /tmp/prueba
```
