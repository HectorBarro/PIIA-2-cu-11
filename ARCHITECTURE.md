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
<<<<<<< HEAD
- **App Streamlit** (`src/app.py`): solo la interfaz. Carga y muestra la imagen, lanza el procesamiento, enseña los resultados, deja corregirlos, responde preguntas sobre el documento y exporta a Excel, CSV y JSON.
- **Evaluación** (`script/`): procesa el dataset con las mismas funciones de `src/`, compara con la verdad de referencia y guarda métricas en `output/`.
=======
- **App Streamlit** (`src/app.py`): solo la interfaz. Carga y muestra la imagen, lanza el procesamiento, enseña los resultados en tablas y responde preguntas sobre el documento. La corrección de los resultados y la exportación a Excel, CSV y JSON están pendientes.
- **Evaluación** (`script/`): procesa el dataset con las mismas funciones de `src/`, compara con la verdad de referencia y guarda métricas y tiempos en `output/`.
- **Referencias depuradas** (`data/processed/`): CSV utilizados para evaluar la extracción, vinculados a las imágenes de `data/raw/`.
>>>>>>> d06cca564e17d3a71e978283e030c7d1a14f12b4

## Flujo entre componentes
La persona usuaria sube una imagen en la app. La app la pasa al cliente del modelo, que la envía a Groq junto con el prompt y el esquema y recibe el tipo de documento y las entidades. La validación comprueba el JSON. La app muestra el resultado, la persona lo corrige si hace falta y lo exporta.

Las preguntas conversacionales envían a Groq el prompt base, el resultado JSON procesado, la pregunta y el historial reciente; no vuelven a enviar la imagen. Groq traduce la pregunta a una intención y rutas JSON candidatas, sin generar valores ni respuestas factuales. La integración resuelve las rutas en Python, verifica que existan y crea la respuesta a partir de sus valores. Si la pregunta es ambigua o falta un valor, solicita aclaración y puede sugerir rutas existentes. Las preguntas ajenas al documento se rechazan. El chat no calcula ni deduce valores.

La extracción de un campo adicional sí vuelve a enviar la imagen a Groq. El valor encontrado se añade a `additional_fields`, separado de `entities`, para conservar intacto el esquema del documento. Los resultados y los historiales por documento viven solo en la sesión actual de Streamlit.

<<<<<<< HEAD
La evaluación del procesamiento corre aparte, sin la app: recorre muestras de `data/raw/` con las mismas funciones de `src/` y compara los resultados con su verdad de referencia.
=======
La evaluación corre aparte, sin la app: recorre las imágenes de `data/raw/` y compara cada resultado con la referencia depurada de `data/processed/`.
>>>>>>> d06cca564e17d3a71e978283e030c7d1a14f12b4
