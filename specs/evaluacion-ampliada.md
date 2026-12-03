---
description: Reparte la evaluación del modelo en lotes disjuntos de 20 documentos que cada integrante ejecuta con su clave de Groq durante varios días, sube cada lote al repositorio, los junta en un CSV agregado y muestra ese agregado en la pestaña «Reporte de métricas».
state: En curso
---

# Spec — Evaluación ampliada entre los tres integrantes

## Lo que ya existe
- `script/evaluar_metricas.py` (ver `specs/evaluacion-metricas.md`) procesa 12 facturas y 12 informes de alta (`sample_documents(..., per_type=12, seed=42)`). Llama a Groq una vez por documento y escribe dos CSV en `output/`, que no se versiona.
- `evaluate_document()` devuelve las filas `metrics` y `model_test` de un documento.
- `summarize_metrics()`, `METRICS_FIELDS` y `load_latest_metrics()` están en `src/procesamiento_documental/metricas.py`.
- La pestaña «Reporte de métricas» muestra en «Última evaluación» el `metricas_*.csv` más reciente de `output/`.

## Por qué
La cuota de Groq (200 000 tokens al día por clave en el nivel `on_demand`, unos 4.700 tokens por documento) solo da para unos 24 documentos por clave y día. Las cifras de 24 documentos tienen mucha incertidumbre: un fallo mueve el acierto en 4 puntos. Si los tres integrantes evalúan lotes distintos con sus claves durante 3 o 4 días, se llega a unos 180-240 documentos. Cada lote es de 20 documentos (10 por tipo), y no de 24, para que quepa con holgura en la cuota del día: en el primer lote de 24, el último documento se quedó sin cuota.

Hay que resolver cuatro cosas:
- los lotes no pueden repetir documentos, aunque alguien se salte un día;
- un lote cortado por la cuota tiene que poder terminarse otro día sin repetir lo hecho;
- en el agregado no se pueden mezclar mediciones de modelos o prompts distintos;
- los tres tienen que poder subir sus resultados sin conflictos en git.

## Qué construir
1. **Lotes disjuntos** en `ingesta.py`:
   - `batch_number(member, day, members=3) = (day - 1) * members + member`. Lanza `ValueError` si el integrante no está entre 1 y `members`, o si el día es menor que 1.
   - `batch_documents(documents, batch, per_type, *, seed, take=None)`:
     - baraja una vez cada tipo con `random.Random(seed)`;
     - el lote `k` toma el tramo `[(k-1)*per_type, k*per_type)` de cada tipo;
     - `take` usa solo los primeros `take` de cada tipo del lote, para pruebas cortas;
     - lanza `ValueError` si el lote no cabe.
2. **Lotes en `script/evaluar_metricas.py`:**
   - `--integrante {1,2,3}` y `--dia N` van juntos. Con ellos:
     - la muestra es `batch_documents(load_dataset(), lote, BATCH_PER_TYPE, seed=42, take=per_type)`, con `BATCH_PER_TYPE = 10`;
     - `--per-type` no puede pasar de 10;
     - además de los dos CSV de `output/`, se escribe `resultados/evaluacion/lote_<NN>.csv` con `BATCH_FIELDS` (`lote`, `integrante`, `fecha`, `modelo`, `prompt_version`, `METRICS_FIELDS`, latencias de clasificación y extracción, tokens de entrada y salida, e intentos).
   - Si el lote ya existe:
     - se reutilizan sus filas sin `etapa_error` y solo se procesan los documentos que faltan o fallaron;
     - el fichero se reescribe tras cada documento;
     - si se midió con otro modelo u otra `PROMPT_VERSION`, el script termina con un error y no lo toca.
   - El resumen que imprime es el del lote completo.
   - Sin los argumentos nuevos, nada cambia.
3. **Agregado:**
   - En `metricas.py`:
     - `write_batch()` y `load_batch()`, que devuelve las filas con sus tipos;
     - `merge_batches(batch_dir)`: ordena por lote y documento. Lanza `ValueError` si un documento está en dos lotes, si se mezclan modelos o `PROMPT_VERSION`, o si una cabecera no es `BATCH_FIELDS`;
     - `load_aggregate(path)`: devuelve `None` si no existe;
     - `summarize_model_test()` y los textos de los dos resúmenes.
   - `script/agregar_evaluacion.py [--precio-entrada] [--precio-salida]` escribe `resultados/evaluacion_agregada.csv` e imprime los resúmenes, con el veredicto de los objetivos.
4. **App:** la sección «Última evaluación» pasa a ser «Evaluación agregada».
   - Lee el agregado con `load_aggregate()`.
   - Muestra los documentos, lotes, integrantes, modelo y `PROMPT_VERSION`, las cifras de antes, la latencia p95 y la tabla por documento.
   - Sin agregado, muestra los dos comandos. Con un fichero inválido, muestra el error. La pestaña no se rompe en ningún caso.
5. **Docker:** `resultados/` se monta como volumen de solo lectura.

## Restricciones
- Esta spec deja sin efecto la restricción «No se sube ningún CSV al repo» de `specs/evaluacion-metricas.md`, solo para `resultados/`. `output/` sigue sin versionarse, y sus CSV no cambian de columnas.
- Los lotes y el agregado no guardan valores extraídos ni de referencia (ni `extraction_raw` ni `missing_fields`).
- Cada integrante solo escribe su propio `lote_<NN>.csv`. El agregado se genera con un script y es determinista.
- La lógica vive en `src/`: los scripts orquestan, y `src/app.py` solo coloca los componentes.
- Los umbrales de calidad (`MIN_CLASSIFICATION_ACCURACY`, `MIN_VALID_JSON_RATE`, `MAX_P95_LATENCY_S` y `MAX_DATASET_COST_USD`) pasan a `metricas.py`, porque los usan los dos scripts y la app.
- El precio de Groq tiene valor por defecto: `DEFAULT_INPUT_PRICE` (0,80 USD por millón de tokens de entrada) y `DEFAULT_OUTPUT_PRICE` (4,00 USD por millón de salida), en `metricas.py` y consultados el 03-12-2026. Así, los dos scripts calculan siempre el coste y dan un veredicto. `--precio-entrada` y `--precio-salida` lo cambian, cada uno por separado, y ya no tienen que ir juntos. Esto sustituye la restricción de `specs/evaluacion-metricas.md` según la cual, sin precios, no se calcula el coste.
- La medición del 26-11-2026 (`PROMPT_VERSION` 1.2) no entra en el agregado: los prompts están en 1.3 y no sería comparable.

## Criterios de aceptación
- `tests/test_ingesta.py`:
  - los lotes 1 a 12 no comparten documentos;
  - cada lote trae `per_type` documentos de cada tipo y es reproducible;
  - `take` toma los primeros del lote;
  - un lote que no cabe, o un integrante o día fuera de rango, dan `ValueError`.
- `tests/test_evaluar_metricas.py`:
  - un lote queda guardado con su número, integrante, modelo y `PROMPT_VERSION`;
  - al relanzarlo, solo se repiten los documentos con error;
  - un lote de otro modelo termina con error y no se modifica;
  - los lotes de dos integrantes no comparten documentos;
  - los argumentos de lote inválidos dan un error de argumentos;
  - el agregador junta los lotes, y sin lotes avisa.
- `tests/test_metricas.py`:
  - un lote vuelve igual tras escribirlo y leerlo;
  - `merge_batches()` ordena, y rechaza los duplicados, las mezclas de modelo o `PROMPT_VERSION` y las cabeceras ajenas;
  - `summarize_model_test()` da el acierto, la latencia p95 y los tokens esperados.
- `tests/test_app.py`: la sección «Evaluación agregada» con agregado, sin él y con un fichero inválido.
- `python -m pytest`, `ruff check .` y `ruff format --check .` en verde.
- `README.md` documenta el calendario de lotes, el flujo diario y el agregador.
- Prueba manual con la API real:
  - un lote corto (`--per-type 2`) deja `lote_<NN>.csv`;
  - al relanzarlo, no vuelve a llamar a Groq para los documentos correctos;
  - el agregado se ve en la app con las mismas cifras que imprime el agregador.
  - El lote de prueba se borra antes de la campaña.
- Al terminar la campaña, las cifras del agregado se anotan en `README.md`, en «Tecnologías», y la spec pasa a «Hecha».
