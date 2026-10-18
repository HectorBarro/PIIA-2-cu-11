---
description: La interfaz es una app de Streamlit que solo contiene la presentación; la lógica vive en src/.
state: Aceptado
---

# ADR — Interfaz en Streamlit

## Decisión
La herramienta interactiva es una app de Streamlit (`app.py`). La app solo contiene la interfaz: carga y visor de imágenes, edición de resultados y exportación. La ingesta, las llamadas al modelo y la validación viven en `src/`, para que el script de evaluación use exactamente el mismo código.

## Motivación
SDG propuso Streamlit en la reunión 1 y en la planificación. Permite construir la demo en Python, sin un frontend aparte, y trae lo que necesita la planificación: subida de ficheros, visor de imágenes, tablas editables y `st.download_button` para exportar.

## Alternativas consideradas
- Gradio. Rechazada: SDG propuso Streamlit, y Gradio no aporta nada que la planificación necesite.
- Frontend web propio con una API aparte. Rechazada: cuesta semanas que no aportan al objetivo, que es demostrar el procesamiento de documentos.

## Referencias
- https://streamlit.io/
- `docs/Planificación.pdf`, `docs/Reuniones/Reunión1.docx`
