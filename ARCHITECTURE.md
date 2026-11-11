# ARCHITECTURE.md — Sistema de procesamiento documental mediante IA

## Diagrama

```
                 Usuario
                    |  imagen JPEG, correcciones, preguntas
                    v
   +----------------------------------+   imagen + prompt + esquema   +----------------+
   |  App Streamlit (app.py)          | ----------------------------> |                |
   |  carga, visor, edición, export   | <---------------------------- |  API de Groq   |
   +----------------------------------+   tipo + JSON / respuesta     |  (GROQ_MODEL)  |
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
- **Ingesta** (`src/`): lee las imágenes JPEG y los CSV de verdad de referencia de `data/raw/`.
- **Cliente del modelo** (`src/`): la única pieza que habla con Groq. Monta la petición con la imagen, el prompt y el esquema; lee la clave y el modelo del entorno; gestiona los fallos de conexión y los reintentos.
- **Prompts y esquemas** (`src/`): las categorías de clasificación (`bill`, `discharge_summary`) y el esquema JSON de las entidades, con los mismos campos que la verdad de referencia.
- **Validación** (`src/`): comprueba que la respuesta es un JSON válido según el esquema y marca los campos ausentes.
- **App Streamlit** (`app.py`): solo la interfaz. Carga y muestra la imagen, lanza el procesamiento, enseña los resultados, deja corregirlos, responde preguntas sobre el documento y exporta a Excel, CSV y JSON.
- **Evaluación** (`script/`): procesa el dataset con las mismas funciones de `src/`, compara con la verdad de referencia y guarda métricas y tiempos en `output/`.
- **Referencias depuradas** (`data/processed/`): CSV utilizados para evaluar la extracción, vinculados a las imágenes de `data/raw/`.

## Flujo entre componentes
La persona usuaria sube una imagen en la app. La app la pasa al cliente del modelo, que la envía a Groq junto con el prompt y el esquema y recibe el tipo de documento y las entidades. La validación comprueba el JSON. La app muestra el resultado, la persona lo corrige si hace falta y lo exporta. Las preguntas en lenguaje natural siguen el mismo camino, con la pregunta en lugar del esquema.

La evaluación corre aparte, sin la app: recorre las imágenes de `data/raw/` y compara cada resultado con la referencia depurada de `data/processed/`. La app utiliza la misma comparación para sus resultados de sesión.
