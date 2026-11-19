---
description: La inferencia se hace con la API de Groq; el modelo concreto se lee de GROQ_MODEL y no se fija en el código.
state: Aceptado
---

# ADR — Inferencia con la API de Groq

## Decisión
La clasificación, la extracción de entidades y las preguntas sobre el documento se resuelven llamando a la API de Groq. El nombre del modelo se lee de la variable de entorno `GROQ_MODEL` y la clave de `GROQ_API_KEY`. Este ADR no fija el modelo: el candidato está en `README.md` y se confirma con `specs/evaluacion-metricas.md`.

## Motivación
SDG indicó Groq como servicio de inferencia. No requiere GPU propia, y Groq ofrece modelos multimodales con salida JSON ajustada a un esquema. Sus modelos con visión están en *preview* y pueden retirarse, por eso el modelo se cambia sin tocar el código.

## Alternativas consideradas
- Inferencia local con vLLM y un modelo abierto. Aplazada: requiere una GPU que no tenemos. Queda como ampliación en `README.md`.
- Otros proveedores de API. Rechazada: SDG indicó Groq.
- Fijar el nombre del modelo en el código. Rechazada: si Groq retira el modelo habría que cambiar código.

## Referencias
- https://console.groq.com/docs/vision
- https://console.groq.com/docs/structured-outputs
- `docs/Planificación.pdf`
