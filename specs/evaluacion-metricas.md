---
description: Reduce la evaluación de métricas a 24 documentos por la cuota de Groq, lleva el resumen a src/ y muestra el último reporte guardado en la pestaña «Reporte de métricas».
state: Pendiente
---

# Spec — Evaluación de métricas acotada y reporte en la app

## Qué construir
Tres cambios sobre lo que ya existe en `script/evaluar_metricas.py`, `src/procesamiento_documental/metricas.py` y `src/app.py`:

1. **Muestra de 24 documentos.** `script/evaluar_metricas.py` procesa por defecto 12 facturas y 12 informes de alta, elegidos con `sample_documents(load_dataset(), per_type=12, seed=42)`. Un argumento opcional `--per-type N` (entero mayor que 0) cambia el número de cada tipo sin tocar el código. El resto del script no cambia: sigue escribiendo una fila por documento en `output/metricas_<AAAAMMDD-HHMMSS-ffffff>.csv` con las mismas columnas, y sigue imprimiendo el resumen al terminar.

2. **Resumen y lectura del reporte en `src/`.** En `src/procesamiento_documental/metricas.py` se añaden:
   - `METRICS_FIELDS`, la lista de columnas del CSV, que hoy es `FIELDS` en el script. El script pasa a importarla.
   - `summarize_metrics(rows: list[dict]) -> MetricsSummary`, con el cálculo que hoy hace `main()` del script. `MetricsSummary` es una dataclass congelada con: `documents`, `classified`, `correct_classifications`, `extracted`, `total_fields`, `correct_fields`, `missing_fields`, `incorrect_fields`, `complete_documents`, `invalid_json`, `api_failures`, `failures_by_kind` (`dict[str, int]`) y `mean_seconds` (`float | None`, `None` si no hay filas). Usa las mismas reglas que hoy: una fila sin clasificación queda fuera del acierto de clasificación, y una fila sin campos evaluables queda fuera del acierto de extracción.
   - `load_latest_metrics(output_dir: Path) -> MetricsReport | None`. Busca los ficheros `metricas_*.csv` de `output_dir`, elige el más reciente por la fecha de su nombre y lo lee. Devuelve `None` si no hay ninguno. `MetricsReport` es una dataclass congelada con `path`, `created_at` (`datetime`, sacada del nombre) y `rows` (`list[dict]`). Las filas vuelven con los tipos con que se escribieron: `True`/`False` como booleanos, conteos como `int`, `tiempo_s` como `float` y las celdas vacías como `""`, igual que las filas que produce `evaluate_document()`. Así `summarize_metrics()` da el mismo resultado sobre las filas leídas que sobre las filas en memoria. Si la cabecera del CSV no coincide con `METRICS_FIELDS`, lanza `ValueError` con el nombre del fichero.

   El script imprime el resumen a partir de `summarize_metrics()`, con los mismos textos que hoy.

3. **Último reporte en la app.** La pestaña «Reporte de métricas» conserva todo lo que muestra ahora (el resumen de los documentos procesados en la sesión) y añade al final una sección «Última evaluación»:
   - llama a `load_latest_metrics()` con el directorio `output/` de la raíz del proyecto;
   - muestra la fecha del reporte y el nombre del fichero;
   - muestra con `st.metric` las cifras de `summarize_metrics()`: acierto de clasificación (`correct_classifications`/`classified`), campos correctos (`correct_fields`/`total_fields`), documentos completos (`complete_documents`/`extracted`), JSON inválidos, fallos de API y tiempo medio; y los fallos por tipo debajo;
   - muestra la tabla por documento con `st.dataframe`;
   - si `load_latest_metrics()` devuelve `None`, muestra un aviso con el comando `python script/evaluar_metricas.py`; si lanza `ValueError`, muestra el error. En ninguno de los dos casos se rompe la pestaña.

## Por qué
La cuota del modelo de Groq no da para procesar los 40 documentos de la muestra actual: en la ejecución del 11-11-2026, 18 de los 40 fallaron por cuota y 9 por errores de la API, y solo 13 llegaron a compararse con la referencia. Con 24 documentos la evaluación cabe en la cuota y sus cifras significan algo.

El resultado de la evaluación solo se ve hoy en la consola de quien ejecuta el script o abriendo el CSV. Mostrarlo en la app permite enseñarlo y comentarlo sin herramientas aparte, junto al resumen de la sesión.

## Restricciones
- Aplica `decisions/interfaz-streamlit.md`: el cálculo del resumen y la lectura del CSV viven en `src/`. `src/app.py` solo coloca los componentes, y el script solo orquesta.
- Mostrar el reporte no llama a Groq ni procesa documentos.
- El CSV sigue sin guardar valores extraídos ni de referencia, como hasta ahora.
- `output/` está en `.gitignore`: cada máquina ve sus propias ejecuciones. No se sube ningún CSV al repo.
- No cambian `compare_extraction()`, las columnas del CSV ni `script/prueba_modelo.py`.
- Queda fuera: elegir entre reportes antiguos, comparar ejecuciones, lanzar la evaluación desde la app y exportar el reporte.

## Criterios de aceptación
- `tests/test_evaluar_metricas.py` comprueba, sin red, que:
  - sin argumentos, la muestra tiene 12 documentos de cada tipo y es la misma que `sample_documents(..., per_type=12, seed=42)`;
  - con `--per-type 3`, tiene 3 de cada tipo;
  - `--per-type 0` termina con un error de argumentos.
- `tests/test_metricas.py` comprueba, sin red, que:
  - `summarize_metrics()` da los conteos esperados para unas filas de ejemplo que incluyen un documento correcto, uno con campos incorrectos y ausentes, uno con JSON inválido sin objeto, uno con fallo de clasificación por cuota y uno con fallo de extracción por API;
  - `summarize_metrics([])` devuelve ceros y `mean_seconds` igual a `None`;
  - con tres `metricas_*.csv` en un directorio temporal, `load_latest_metrics()` devuelve el de fecha más reciente en el nombre, aunque no sea el último modificado;
  - las filas escritas con `csv.DictWriter` a partir de filas de `evaluate_document()` vuelven iguales tras `load_latest_metrics()`, y `summarize_metrics()` da el mismo resultado sobre ambas;
  - sin ningún `metricas_*.csv`, `load_latest_metrics()` devuelve `None`;
  - con una cabecera distinta de `METRICS_FIELDS`, lanza `ValueError` con el nombre del fichero.
- `tests/test_app.py` comprueba con `AppTest`, sin red y sustituyendo `load_latest_metrics()` por una función de prueba, que:
  - con un reporte, la pestaña muestra la sección «Última evaluación» con el acierto de clasificación y la tabla por documento, y el resumen de la sesión sigue apareciendo;
  - sin reporte, muestra el aviso con `python script/evaluar_metricas.py`.
- `script/evaluar_metricas.py` y `src/app.py` no contienen el cálculo del resumen ni la lectura del CSV (revisión del diff en el PR).
- Prueba manual con la API real, anotada en el PR: ejecutar `python script/evaluar_metricas.py`, comprobar que procesa 24 documentos y cuántos fallan por cuota, abrir la app y comprobar que «Última evaluación» muestra ese fichero con las mismas cifras que imprimió el script.
- `README.md` actualizado: muestra de 12 por tipo, el argumento `--per-type` y la sección «Última evaluación» de la pestaña.
- `python -m pytest`, `ruff check .` y `ruff format --check .` en verde.
