# ARCHITECTURE.md — Sistema de procesamiento documental mediante IA

## Diagrama

```
                 Usuario
                    |  imagen JPEG, correcciones, preguntas, campo adicional
                    v
   +----------------------------------+   imagen o JSON + pregunta    +----------------+
   |  App Streamlit (src/app.py)      | ----------------------------> |                |
   |  carga, visor, edición, export   | <---------------------------- |  API de Groq   |
   +----------------------------------+ tipo + JSON / respuesta       |  (GROQ_MODEL)  |
                    |  usa                                            |                |
                    v                                                 +----------------+
   +----------------------------------+                                       ^
   |  src/                            | --------------------------------------+
   |  ingesta, cliente del modelo,    |
   |  prompts y esquemas, validación  |
   +----------------------------------+
                    ^  usa
                    |
   +----------------------------------+   imágenes + verdad   +----------------------+
   |  Evaluación (script/)            | <-------------------- |  data/raw/           |
   +----------------------------------+                       +----------------------+
                    |  métricas y resultados
                    v
               output/
```

## Componentes
- **Ingesta** (`src/`): lee las imágenes JPEG de `data/raw/` y los CSV de verdad de referencia limpia de `data/processed/`.
- **Cliente del modelo** (`src/`): la única pieza que habla con Groq. Monta la petición con la imagen, el prompt y el esquema; lee la clave y el modelo del entorno; gestiona los fallos de conexión y los reintentos.
- **Prompts y esquemas** (`src/`): las categorías de clasificación (`bill`, `discharge_summary`) y el esquema JSON de las entidades, con los mismos campos que la verdad de referencia.
- **Validación** (`src/`): comprueba que la respuesta es un JSON válido según el esquema y marca los campos ausentes.
- **App Streamlit** (`src/app.py`): solo la interfaz. Carga y muestra la imagen, lanza el procesamiento, enseña los resultados en tablas editables, deja marcarlos como validados por una persona y responde preguntas sobre el documento. La conversión entre el JSON y las tablas y su validación viven en `src/`. La exportación a Excel, CSV y JSON está pendiente.
- **Evaluación** (`script/`): procesa el dataset con las mismas funciones de `src/`, compara con la verdad de referencia y guarda métricas y tiempos en `output/`.
- **Referencias depuradas** (`data/processed/`): CSV utilizados para evaluar la extracción, vinculados a las imágenes de `data/raw/`.

## Flujo entre componentes
La persona usuaria sube una imagen en la app. La app la pasa al cliente del modelo, que la envía a Groq junto con el prompt y el esquema y recibe el tipo de documento y las entidades. La validación comprueba el JSON. La app muestra el resultado, la persona lo corrige si hace falta y lo exporta.

Las preguntas conversacionales envían a Groq solo el JSON del documento y el historial de la conversación; no vuelven a enviar la imagen. El JSON es el último que la persona ha marcado como validado, junto con la lista de sus cambios respecto al que extrajo el modelo, que calcula `src/`; mientras no se haya validado ninguno, es el del modelo. La respuesta estructurada incluye campos de evidencia, que la integración verifica contra las entidades, los campos adicionales o los metadatos del resultado antes de mostrarlos. Las preguntas ajenas al documento se rechazan.

La extracción de un campo adicional sí vuelve a enviar la imagen a Groq. El valor encontrado se añade a `additional_fields`, separado de `entities`, para conservar intacto el esquema del documento. Los resultados y los historiales por documento viven solo en la sesión actual de Streamlit.

La evaluación corre aparte, sin la app: recorre las imágenes de `data/raw/` y compara cada resultado con la referencia depurada de `data/processed/`.
