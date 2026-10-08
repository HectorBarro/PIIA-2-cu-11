--
description: Los datasets de entrenamiento se guardan en Parquet particionado por 
fecha, no en CSV.
state: Aceptado
--
# ADR — Formato de datasets: Parquet particionado por fecha

## Decisión
Los datasets de entrenamiento se guardan en Parquet particionado por fecha
(`ventas/fecha=2026-01-01/`), no en CSV.

## Motivación
En CSV el dataset de ventas ocupa 4 GB y tarda 6 minutos en cargar en cada experimento. Parquet, columnar y particionado, reduce eso a segundos porque cada experimento lee solo las particiones que necesita.

## Alternativas consideradas
- Seguir con CSV. Rechazada: la carga lenta penaliza cada iteración.
- Feather. Rechazada: sin particionado nativo ni soporte fuera de Python.

## Referencias
- Documentación de `pyarrow`.
- Benchmark interno de carga CSV frente a Parquet.