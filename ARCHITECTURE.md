# ARCHITECTURE.md — Sistema de procesamiento documental mediante IA

Este documento describe las piezas del sistema, de qué se responsabiliza cada
una y cómo circula la información entre ellas. Las razones de cada elección
están en los ADRs de [`decisions/`](decisions/), y lo que hace cada
funcionalidad, en [`specs/`](specs/).

## Diagramas

La arquitectura se muestra en dos niveles, como en el
[modelo C4](https://c4model.com/): primero las piezas del sistema y lo que
intercambian, y después los módulos de `src/` y quién llama a quién. En los
dos, las flechas van de quien llama, usa, lee o escribe hacia lo llamado o lo
leído, y las etiquetas dicen qué viaja.

### Vista general

```mermaid
flowchart TB
    U([Persona usuaria])
    EQ([Equipo])

    APP["<b>App Streamlit</b><br/>src/app.py<br/>solo presentación"]
    SES[("st.session_state<br/>resultados, revisiones<br/>e historial del chat")]
    FILES[/"Ficheros exportados<br/>.json · .csv · .xlsx"/]
    SRC["<b>Lógica</b><br/>src/procesamiento_documental/<br/>clasificar, extraer, validar,<br/>consultar, exportar, medir"]
    SCR["<b>Evaluación</b><br/>script/evaluar_metricas.py"]
    GROQ{{"<b>API de Groq</b><br/>modelo de GROQ_MODEL"}}

    RAW[("data/raw/<br/>1000 JPEG +<br/>verdad original")]
    PROFILES[("data/profiles/<br/>perfiles locales editables")]
    OCR["RapidOCR local<br/>texto + coordenadas"]
    NB["Notebooks/<br/>limpieza_datos.ipynb"]
    PROC[("data/processed/<br/>verdad limpia")]
    OUT[("output/<br/>reportes CSV")]

    U -- "imagen/PDF, perfiles,<br/>correcciones, preguntas" --> APP
    APP <--> SES
    APP -- "descargas" --> FILES
    APP -- "llama a sus funciones" --> SRC
    APP --> OCR
    APP <--> PROFILES
    OCR -- "bloques OCR" --> APP
    EQ -- "ejecuta" --> SCR
    SCR -- "misma tubería que la app" --> SRC
    SRC -- "imagen o JSON + prompt<br/>→ respuesta JSON" --> GROQ
    SRC -- "lee" --> RAW
    SRC -- "lee" --> PROC
    RAW --> NB --> PROC
    SCR -- "escribe" --> OUT
    SRC -- "lee el último reporte" --> OUT
```

La persona usuaria solo trata con la app, y el equipo lanza la evaluación
aparte. La app y el script usan la misma lógica de `src/`, que es la única que
llama a Groq. Los ficheros subidos se procesan en memoria; los perfiles solo se
guardan localmente cuando la persona lo confirma. El estado de cada documento
vive en la sesión de Streamlit, y los reportes, en `output/`.

### Componentes de `src/`

```mermaid
flowchart LR
    APP["App Streamlit<br/>src/app.py"]
    SCR["script/<br/>evaluar_metricas.py"]

    subgraph SRC["src/procesamiento_documental/"]
        subgraph APOYO["Apoyo a la interfaz"]
            TAB["tablas.py<br/>JSON ↔ tablas"]
            TPF["tablas_perfil.py<br/>JSON de perfil ↔ tablas"]
            EXP["exportacion.py<br/>JSON, CSV, Excel"]
            OCR["localizacion.py<br/>OCR + cajas"]
            PRF["perfiles.py<br/>perfiles → JSON Schema"]
        end
        subgraph CONSULTA["Fachada de la app"]
            INT["integraciones.py<br/>procesar, preguntar,<br/>campo adicional"]
            REV["revision.py<br/>cambios de la persona"]
            MSG["mensajes.py<br/>errores en castellano"]
        end
        subgraph NUCLEO["Procesamiento de un documento"]
            PIPE["pipeline.py<br/>clasificar → extraer<br/>→ validar"]
            CLI["cliente.py<br/>ModelClient<br/><b>única pieza que<br/>habla con Groq</b>"]
            VAL["validacion.py<br/>esquema +<br/>campos ausentes"]
            ESQ[["Hospital_Bill.json<br/>Discharge_Summary.json"]]
            PRO["prompts.py<br/>PROMPT_VERSION"]
        end
        subgraph DATOS["Dataset y métricas"]
            ING["ingesta.py<br/>dataset, imagen<br/>→ data URL"]
            MET["metricas.py<br/>comparación<br/>y reportes"]
        end
    end

    GROQ{{"API de Groq"}}

    APP --> TAB
    APP --> EXP
    APP --> INT
    APP --> ING
    APP --> OCR
    APP --> PRF
    APP --> MET
    APP --> MSG
    SCR --> PIPE
    SCR --> ING
    SCR --> MET
    INT --> REV
    INT --> MSG
    INT --> PIPE
    INT --> ING
    INT --> PRF
    EXP --> TAB
    INT -- "preguntas,<br/>campo adicional" --> CLI
    TAB --> VAL
    PIPE --> VAL
    PIPE --> CLI
    VAL --> ESQ
    CLI --> ESQ
    CLI --> PRO
    CLI --> GROQ
    PRF --> ESQ
```

Solo `cliente.py` tiene una flecha hacia Groq: ni la app, ni el script, ni el
resto de módulos llaman a la API directamente. Los módulos se agrupan por
función: la fachada que usa la app, el procesamiento de un documento, el apoyo
a la edición y la exportación, y la lectura del dataset y las métricas. El
detalle de cada uno está en la tabla siguiente.

## Componentes

| Componente | Responsabilidad | Recibe | Produce |
|---|---|---|---|
| **App Streamlit** (`src/app.py`) | Presentación para el dataset médico y documentos propios: selección y edición de perfiles, PDF multipágina, extracción, revisión, chat y exportación. | Imágenes JPEG/PNG o PDF, campos de perfil, datos editados y preguntas. | Llamadas a OCR, perfiles, integraciones, validación y exportación. |
| **Estado de sesión** (`st.session_state`) | Guarda por documento el resultado del modelo con sus campos adicionales (`document_results`), la revisión humana con el JSON corregido, la marca de validación y la copia del último JSON validado (`document_reviews`), y el historial del chat (`chat_histories`). No hay base de datos: todo vive solo durante la sesión. | Lo que escribe la app. | Lo que lee la app al repintarse. |
| **Integraciones** (`integraciones.py`) | Fachada entre la interfaz y la lógica. `procesar_documento()` convierte la imagen y llama a la tubería; `responder_pregunta()` y `extraer_campo_adicional()` llaman al cliente y comprueban la respuesta. Además valida las propuestas de perfil y las extracciones OCR, y responde preguntas sobre JSON de cualquier perfil. Los fallos del procesamiento vuelven traducidos al castellano por `mensajes.py`; los de la consulta y el campo adicional salen como `ErrorProcesamiento`, que conserva la etapa, el texto técnico y los datos del `ModelError`, y da su mensaje en castellano en `message`. | Bytes de la imagen, perfil, bloques OCR, pregunta, historial, JSON validado. | `ResultadoProcesamiento` (tipo, entidades, validación, latencias, error), `ResultadoPregunta` (respuesta, evidencias, cambios) y datos validados con referencias OCR. |
| **Tubería** (`pipeline.py`) | Procesa un documento en serie: clasifica, extrae con el esquema del tipo y valida. Registra en qué etapa falla (`classification` o `extraction`). Normaliza el JSON validado sin depender del modelo: `financials.insurance_adjustment` se guarda en valor absoluto y, en los informes de alta, `procedures` queda con un procedimiento por objeto. La usan la app y el script, así que los dos procesan igual. | `ModelClient` y la imagen como *data URL*. | `DocumentResult`. |
| **Cliente del modelo** (`cliente.py`) | La única pieza que habla con Groq. Lee `GROQ_API_KEY` y `GROQ_MODEL` del entorno, pide `json_object` con `temperature=0`, reintenta los fallos transitorios (hasta 5 intentos, respetando `retry-after`) y, si la respuesta no cumple el esquema, le devuelve al modelo sus errores para que la corrija (hasta 3 llamadas). Mide latencia y tokens. | Mensajes de `prompts.py` y el esquema que debe cumplir la respuesta. | `ModelResponse` (contenido, latencia, tokens, intentos) o `ModelError` (tipo de fallo, código HTTP, código de error de Groq y, si lo hay, el texto rechazado). |
| **Prompts** (`prompts.py`) | Construye las peticiones: clasificación (`bill`, `discharge_summary`), extracción con el esqueleto del esquema, preguntas y campo adicional. Fija `PROMPT_VERSION` para poder comparar evaluaciones. | Imagen, tipo documental, contexto JSON, pregunta. | Lista de mensajes y esquema de la respuesta. |
| **Perfiles** (`perfiles.py`) | Valida rutas editables y genera el esquema JSON para grupos, campos y listas repetibles. Carga perfiles médicos iniciales y persiste perfiles personalizados solo tras confirmación. | Definición del perfil. | `DocumentProfile` y JSON Schema Draft 2020-12. |
| **OCR y localización** (`localizacion.py`) | Reconoce bloques localmente, conservando texto, página, ID estable y caja; asocia evidencias y dibuja cajas, las de una respuesta o todas las del OCR numeradas. | Imágenes de página y referencias de bloque. | Texto OCR y cajas en coordenadas de píxel. |
| **Esquemas** (`src/Hospital_Bill.json`, `src/Discharge_Summary.json`) | Definen los campos de cada tipo, con los mismos campos que la verdad limpia. Ver el [ADR de esquemas](decisions/esquemas-extraccion-documental.md). | — | JSON Schema Draft 2020-12. |
| **Validación** (`validacion.py`) | Comprueba que el JSON de extracción es válido según su esquema y lista los campos ausentes (`null` o lista vacía). | Tipo documental y texto JSON. | `ValidationResult` (válido, errores, campos ausentes, datos). |
| **Mensajes de error** (`mensajes.py`) | Traduce cada fallo, según su etapa, el código HTTP y el código de error de Groq, a qué ha pasado y qué hacer, en castellano. El texto técnico se conserva aparte. | Etapa, tipo de error, código HTTP y código de Groq. | `UserMessage`. |
| **Demostración de fallos** (`demo_errores.py`) | Solo con `DEMO_ERRORES=1` y `?fallo=<escenario>` en la URL. Sustituye el cliente de Groq por uno simulado que no usa la red, devuelve una factura de ejemplo y falla en la etapa del escenario (arranque, clasificación, extracción, OCR, consulta o campo adicional). Sin la variable, la app no lo usa. | Variable de entorno y parámetro de la URL. | `SimulatedClient` y la línea que avisa del modo demostración. |
| **Revisión** (`revision.py`) | Calcula qué campos cambió la persona respecto a lo que extrajo el modelo, para que el chat lo diga. Los cambios no se envían a Groq. | JSON del modelo y JSON validado. | Lista de `EntityChange`. |
| **Tablas** (`tablas.py`) | Convierte el JSON en las tablas que se editan en la app y las tablas editadas de vuelta a JSON, validándolo contra el esquema. | Tipo documental y JSON o tablas. | `DataFrame` por sección o JSON y su validación. |
| **Tablas de perfil** (`tablas_perfil.py`) | Lo mismo para un perfil genérico, que no tiene campos fijos: lee el perfil y reparte los campos sueltos en la tabla `campos` y cada lista en una tabla `lista:<ruta>`, con una columna por campo. Al volver a JSON da a cada celda el tipo de su campo y valida contra el esquema del perfil. | Perfil y JSON o tablas. | `DataFrame` por sección o JSON y su validación. |
| **Exportación** (`exportacion.py`) | Genera en memoria los ficheros de descarga del resultado corregido. | Nombre del documento, tipo, entidades editadas y marca de validación. | Bytes de `.json`, `.csv` y `.xlsx`. |
| **Ingesta** (`ingesta.py`) | Lee el dataset, valida JPEG/PNG/PDF y renderiza los PDF como imágenes de página. | Rutas del dataset o bytes subidos. | Lista de `Document` o imágenes de página. |
| **Métricas** (`metricas.py`) | Compara la extracción con la verdad limpia campo a campo, resume los reportes y localiza el último de `output/`. | JSON de referencia y predicho, CSV de `output/`. | `ExtractionMetrics`, `MetricsSummary`, `MetricsReport`. |
| **Evaluación** (`script/evaluar_metricas.py`) | Procesa una muestra del dataset con la misma tubería que la app, llamando a Groq una vez por documento. Guarda dos CSV e imprime un resumen con el coste estimado y si se cumplen los objetivos de calidad. | Muestra de `ingesta.py`, precios por millón de tokens (fijos en `metricas.py`, o por argumento). | `output/metricas_*.csv` y `output/prueba_modelo_*.csv`. |
| **Limpieza de la verdad** (`Notebooks/limpieza_datos.ipynb`) | Quita de la verdad original los campos que no se ven en las imágenes de su tipo. Se ejecuta una vez y cada vez que cambia un esquema. | CSV de `data/raw/`, que no se modifica. | CSV de `data/processed/`. |
| **API de Groq** (externa) | Ejecuta el modelo seleccionado. | Imagen del flujo médico o bloques OCR, perfil, JSON y pregunta del flujo genérico. | Objeto JSON y uso de tokens, o un error HTTP. |

## Flujo entre componentes

### 1. Procesar un documento del dataset médico ([`prototipo-streamlit`](specs/prototipo-streamlit.md), [`validacion-extraccion`](specs/validacion-extraccion.md))

1. La persona elige una imagen del dataset. La app pasa sus bytes a
   `integraciones.procesar_documento()`.
2. Integraciones la convierte en *data URL* (`ingesta.image_to_data_url`) y
   llama a `pipeline.process_document()`.
3. La tubería pide al cliente la **clasificación**. El cliente envía a Groq la
   imagen con el prompt de `prompts.py` y recibe `{"document_type": ...}`.
4. Con el tipo, la tubería pide la **extracción**. El cliente envía la imagen
   con el esqueleto del esquema de ese tipo. Si la respuesta no cumple el
   esquema, le devuelve al modelo sus errores para que la corrija.
5. `validacion.py` comprueba el JSON final y lista los campos ausentes.
6. La app guarda el `ResultadoProcesamiento` en la sesión y lo muestra en
   tablas editables (`tablas.entities_to_tables`).
7. Si una llamada falla, el cliente lanza `ModelError` con el código HTTP y el
   código de error de Groq, y la tubería lo captura y anota en qué etapa
   ocurrió, sin propagar la excepción. Integraciones lo traduce con
   `mensajes.py`, y la app muestra ese mensaje en castellano y deja plegado el
   texto técnico.

### 1b. Procesar documentos con perfiles

1. La persona sube una imagen JPEG/PNG o un PDF. `ingesta.render_document_pages()`
   valida el contenido y convierte cada página PDF a PNG.
2. `localizacion.recognize_pages()` ejecuta RapidOCR local y asigna a cada bloque
   un ID estable, número de página, texto y caja.
3. Por defecto, `integraciones.detectar_perfil()` elige entre los perfiles
   guardados el que encaja con el texto OCR (o ninguno, y entonces se propone uno
   nuevo). La persona también puede seleccionar un perfil o pedir una propuesta
   basada en los bloques OCR. Puede editar campos, grupos y tipos; solo se guarda al confirmar en
   `data/profiles/`.
4. `cliente.ModelClient.extract_with_profile()` envía los bloques y el esquema
   JSON derivado del perfil a Groq. La respuesta incluye datos y referencias a
   IDs OCR; `integraciones.extraer_con_perfil()` valida el esquema y rechaza
   referencias a bloques inexistentes.
5. La app conserva páginas, bloques y datos en la sesión. Las consultas usan
   el mismo flujo de rutas JSON del documento médico; las referencias de bloque
   permiten dibujar cajas en la página correspondiente.

### 2. Corregir, validar y exportar ([`edicion-exportacion`](specs/edicion-exportacion.md))

1. La persona edita las tablas, las médicas o las del perfil genérico. Ambas
   se validan contra el esquema correspondiente.
2. «Marcar como validado» solo se activa si el JSON editado cumple el
   esquema. Al pulsarlo, la app guarda una copia en la sesión
   (`validated_entities`) como «último JSON validado», junto al original del
   modelo. Cualquier edición posterior quita la marca, pero la copia se
   conserva hasta la siguiente validación.
3. Las descargas del flujo médico ofrecen JSON, CSV y Excel; los perfiles
   genéricos, JSON y CSV. Solo se activan cuando una persona ha validado el
   resultado, y exportan esa última versión validada (`validated_entities` y
   `validated_additional_fields`), no lo editado después. El JSON indica
   `validated_by_human`; los ficheros se generan en memoria.

### 3. Preguntar sobre el documento ([`consulta-documento`](specs/consulta-documento.md))

1. La app llama a `integraciones.responder_pregunta()` con la pregunta, el
   historial del chat de ese documento y el último JSON validado (o el del modelo si no hay
   ninguno validado).
2. `revision.entity_changes()` calcula qué cambió la persona. Esos cambios se
   quedan en Python: no se envían a Groq.
3. El cliente envía a Groq el JSON, la pregunta y los 10 últimos mensajes del
   historial, **sin la imagen**. Groq devuelve una intención y rutas JSON candidatas, no valores.
4. Integraciones comprueba que las rutas existen, lee sus valores del JSON y
   redacta la respuesta. Si usa un dato corregido, lo dice e indica lo que
   había extraído el modelo. Si la pregunta es ambigua o falta el dato, pide
   aclaración. Si la pregunta no trata del documento, la rechaza. Si pide un
   resumen del documento, Groq devuelve la acción `summary` e Integraciones
   redacta el resumen con el tipo y los campos con valor del JSON. El chat no
   calcula ni deduce valores.

**Campo adicional.** `extraer_campo_adicional()` sí vuelve a enviar la imagen a
Groq. El valor se guarda en `additional_fields`, separado de `entities`, para no
romper el esquema.

### 4. Evaluar el modelo ([`evaluacion-metricas`](specs/evaluacion-metricas.md))

1. `limpieza_datos.ipynb` genera la verdad limpia en `data/processed/` a partir
   de `data/raw/`.
2. `evaluar_metricas.py` toma una muestra con `ingesta.sample_documents()`
   (12 facturas y 12 informes, semilla 42) y procesa cada imagen con la misma
   `pipeline.process_document()` que la app.
3. `metricas.compare_extraction()` compara cada resultado con su verdad limpia.
   El script escribe en `output/` un CSV de métricas y otro de la prueba del
   modelo (clasificación, JSON válidos, latencias, tokens e intentos). Al
   terminar imprime el coste estimado y si se cumplen los objetivos de calidad:
   la clasificación acierta al menos el 95 %, los JSON válidos son al menos el
   90 %, la latencia p95 no pasa de 10 s y el coste extrapolado a las 1000
   imágenes no pasa de 10 USD (`MAX_DATASET_COST_USD`). El precio por millón
   de tokens tiene valor por defecto en `metricas.py` (`DEFAULT_INPUT_PRICE`,
   `DEFAULT_OUTPUT_PRICE`), así que el coste siempre se calcula.
4. En la evaluación ampliada ([`evaluacion-ampliada`](specs/evaluacion-ampliada.md)),
   `--integrante` y `--dia` eligen un lote con `ingesta.batch_documents()`, y
   el script guarda además `resultados/evaluacion/lote_<NN>.csv`, que se
   versiona. `agregar_evaluacion.py` junta los lotes con
   `metricas.merge_batches()` en `resultados/evaluacion_agregada.csv`.
5. La app lee el agregado con `metricas.load_aggregate()` y lo muestra. No
   vuelve a evaluar.

## Despliegue con Docker

La app se empaqueta en una imagen (`Dockerfile`) y se arranca con `docker-compose.yml`. El contenedor ejecuta `streamlit run src/app.py` y contiene el código, las dependencias y los modelos de RapidOCR. No contiene el dataset ni los secretos: `data/` y `output/` se montan como volúmenes, y `resultados/` (los lotes de la evaluación ampliada) como volumen de solo lectura; y `GROQ_API_KEY` y `GROQ_MODEL` llegan por variables de entorno. El código sigue resolviendo sus rutas con `Path(__file__)`, así que la disposición dentro de la imagen (`/app/src`, `/app/data`) es la del repositorio.

## Decisiones que dan forma a la arquitectura

| ADR | Efecto en la arquitectura |
|---|---|
| [Inferencia con la API de Groq](decisions/modelo-via-api-groq.md) | El modelo es un servicio externo detrás de un único cliente. El esquema se valida en el cliente, no en Groq. |
| [Esquemas de extracción documental](decisions/esquemas-extraccion-documental.md) | Un esquema por tipo, que comparten cliente, validación, tablas, exportación y evaluación. Por eso existe la verdad limpia. |
| [Interfaz en Streamlit](decisions/interfaz-streamlit.md) | La app es una capa fina sobre `src/`, de modo que el script de evaluación ejecuta el mismo código. |
| [Validar el esquema en el cliente](decisions/validacion-esquema-en-cliente.md) | El cliente es el único punto donde se garantiza el esquema: pide `json_object`, valida y pide corregir. Por eso las tablas, la exportación y la evaluación pueden contar con sus claves. |
| [Consulta por rutas JSON](decisions/consulta-por-rutas-json.md) | La consulta no reenvía la imagen: Groq elige rutas, `integraciones.py` lee los valores y `revision.py` señala los datos corregidos. |
