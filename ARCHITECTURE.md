# ARCHITECTURE.md — Sistema de procesamiento documental mediante IA

## Diagrama

```
                 Usuario
                    |  imagen JPEG, correcciones, preguntas, campo adicional
                    v
   +----------------------------------+   imagen / JSON + pregunta    +----------------+
   |  App Streamlit (src/app.py)      | ----------------------------> |                |
   |  carga, visor, edición, export   | <---------------------------- |  API de Groq   |
   +----------------------------------+ tipo + JSON / respuesta       |  (GROQ_MODEL)  |
                    |  usa                                            |                |
                    v                                                 +----------------+
   +----------------------------------+                                       ^
   |  src/                            | --------------------------------------+
   |  ingesta, cliente del modelo,    |
   |  prompts y esquemas, validación  |
   |  y mensajes de error             |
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
- **Cliente del modelo** (`src/`): la única pieza que habla con Groq. Monta la petición con la imagen y el prompt, que muestra la estructura del esquema; pide a Groq un objeto JSON, comprueba que cumple el esquema y, si no, pide al modelo que lo corrija; lee la clave y el modelo del entorno; gestiona los fallos de conexión y los reintentos.
- **Prompts y esquemas** (`src/`): las categorías de clasificación (`bill`, `discharge_summary`) y el esquema JSON de las entidades, con los mismos campos que la verdad de referencia.
- **Validación** (`src/`): comprueba que la respuesta es un JSON válido según el esquema y marca los campos ausentes.
- **Mensajes de error** (`src/`): traducen cada fallo del modelo, según su etapa, el código HTTP y el código de error de Groq, a una explicación en castellano de qué ha pasado y qué hacer.
- **App Streamlit** (`src/app.py`): solo la interfaz. Carga y muestra la imagen, lanza el procesamiento, enseña los resultados en tablas editables, deja marcarlos como validados por una persona, los exporta a Excel, CSV y JSON y responde preguntas sobre el documento. La conversión entre el JSON y las tablas, su validación y la generación de los ficheros exportados viven en `src/`.
- **Evaluación** (`script/`): procesa el dataset con las mismas funciones de `src/`, compara con la verdad de referencia y guarda métricas y tiempos en `output/`.
- **Referencias depuradas** (`data/processed/`): CSV utilizados para evaluar la extracción, vinculados a las imágenes de `data/raw/`.

## Flujo entre componentes
La persona usuaria sube una imagen en la app. La app la pasa al cliente del modelo, que la envía a Groq junto con el prompt, con la estructura del esquema, y recibe el tipo de documento y las entidades; si una respuesta no cumple el esquema, el cliente le pide al modelo que la corrija. La validación comprueba el JSON. La app muestra el resultado, la persona lo corrige si hace falta y lo exporta. Si una llamada falla, el cliente guarda el código HTTP y el código de error de Groq, y la app muestra el mensaje en castellano de `src/` en lugar del texto técnico, que queda plegado aparte.

Las preguntas conversacionales envían a Groq el prompt base, el JSON del documento, la pregunta y el historial reciente; no vuelven a enviar la imagen. El JSON es el último que la persona ha marcado como validado; mientras no se haya validado ninguno, es el del modelo. Groq traduce la pregunta a una intención y rutas JSON candidatas, sin generar valores ni respuestas factuales. La integración resuelve las rutas en Python, verifica que existan y crea la respuesta a partir de sus valores. Cuando la respuesta usa un dato que la persona corrigió, lo dice e indica el valor que había extraído el modelo: los cambios entre los dos JSON los calcula `src/` y no se envían a Groq. Si la pregunta es ambigua o falta un valor, solicita aclaración y puede sugerir rutas existentes. Las preguntas ajenas al documento se rechazan. El chat no calcula ni deduce valores.

La extracción de un campo adicional sí vuelve a enviar la imagen a Groq. El valor encontrado se añade a `additional_fields`, separado de `entities`, para conservar intacto el esquema del documento. Los resultados y los historiales por documento viven solo en la sesión actual de Streamlit.

La evaluación corre aparte, sin la app: recorre las imágenes de `data/raw/` y compara cada resultado con la referencia depurada de `data/processed/`.
