# Spec — Prueba del modelo de Groq

## Qué construir
Un script que envía una muestra del dataset al modelo de `GROQ_MODEL` y guarda los resultados en `output/`. Para cada imagen pide, en una sola llamada, el tipo de documento (`bill` o `discharge_summary`) y las entidades en un JSON con los mismos campos que la verdad de referencia.

## Por qué
El modelo candidato (`qwen/qwen3.8-27b`) está en *preview* y no lo hemos probado. Antes de construir la app sobre él hay que confirmar que lee nuestros documentos y devuelve un JSON utilizable, en un tiempo y con un coste razonables.

## Restricciones
- Muestra: 20 imágenes de cada tipo, elegidas al azar con semilla fija (`42`).
- La función que llama a Groq vive en `src/`, para que la reutilicen la app y la evaluación. El script en `script/` solo la invoca.
- La clave y el modelo se leen de `GROQ_API_KEY` y `GROQ_MODEL`.
- Si la API devuelve un error 429 (límite de uso), espera y reintenta.
- Solo lee de `data/raw/`.
- Queda fuera comparar los valores extraídos con la verdad de referencia: depende de cómo se traten los campos que no aparecen en la imagen, que se decidirá en un ADR aparte.

## Criterios de aceptación
- Se ejecuta con un solo comando, documentado al principio del script.
- Deja en `output/` un CSV con 40 filas, una por imagen, con estas columnas: fichero, tipo real, tipo predicho, si el JSON es válido, latencia en segundos, tokens de entrada, tokens de salida y respuesta en bruto.
- Imprime un resumen con el acierto en clasificación, el porcentaje de JSON válidos, la latencia media y p95, y el coste estimado.
- `ruff check .` y `ruff format --check .` en verde.
- El resultado (modelo confirmado o descartado) queda anotado en `README.md`.
