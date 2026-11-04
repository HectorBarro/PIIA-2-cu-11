# Reunión 3 — Guía técnica del estado del proyecto

> **CU-11 · Sistema de procesamiento documental mediante IA** (SDG Group · USC)
> Preparada el 29-10-2026 para la reunión con el equipo técnico de SDG.
> Equipo: Héctor Barro, Alejandro Barros y Rodrigo Boquete.

Esta guía recoge lo construido hasta hoy, con el foco en el código de `src/` y en las pruebas de `tests/`. Explica qué hace cada pieza, cómo lo hace y por dónde pasan los datos desde la imagen JPEG hasta el JSON con las entidades. Al final están los resultados de las primeras llamadas reales a Groq, lo que queda pendiente y las preguntas que queremos plantear.

---

## Índice

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [Estado frente a la planificación](#2-estado-frente-a-la-planificación)
3. [Mapa del repositorio](#3-mapa-del-repositorio)
4. [Flujo de datos de extremo a extremo](#4-flujo-de-datos-de-extremo-a-extremo)
5. [`src/` módulo a módulo](#5-src-módulo-a-módulo)
6. [`tests/` prueba a prueba](#6-tests-prueba-a-prueba)
7. [Primeras pruebas reales contra Groq](#7-primeras-pruebas-reales-contra-groq)
8. [Decisiones técnicas tomadas](#8-decisiones-técnicas-tomadas)
9. [Pendiente y próximos pasos](#9-pendiente-y-próximos-pasos)
10. [Preguntas para SDG](#10-preguntas-para-sdg)
11. [Anexo: cómo reproducir todo](#11-anexo-cómo-reproducir-todo)

---

## 1. Resumen ejecutivo

- **El backend básico funciona de punta a punta.** Tres módulos de `src/` encadenan la tubería completa: leer el dataset → codificar la imagen → clasificarla con Groq → extraer sus entidades con el esquema JSON de su tipo.
- **Está probado en dos niveles.** 29 pruebas unitarias que no usan la red (con respuestas de Groq simuladas) y un script que llama a la API real con una imagen del dataset.
- **La clasificación es sólida en lo probado:** 5 de 5 llamadas correctas, entre 0,7 y 1,4 s cada una.
- **La extracción es inestable:** con la misma imagen y el mismo prompt, 2 de 5 llamadas devolvieron un JSON correcto y 3 fueron rechazadas por Groq porque el modelo generó un JSON que no cumplía el esquema. Es el hallazgo principal de esta semana y condiciona el siguiente paso (sección 7).
- **Cuando la extracción sale bien, es buena:** de los campos visibles en la imagen probada, todos coinciden con la verdad de referencia salvo uno.
- **Siguiente paso:** el script de prueba del modelo (`specs/prueba-modelo-groq.md`) sobre 40 imágenes, para medir con datos el acierto, la tasa de JSON válidos, la latencia y el coste antes de construir la app.

---

## 2. Estado frente a la planificación

| Semana | Fase | Estado | Qué hay |
|---|---|---|---|
| 1 | Planificación y diseño | ✅ Cerrada | `ARCHITECTURE.md`, 5 ADRs en `decisions/`, diseño de la interfaz (`docs/Diseño Interfaz.excalidraw`), diagrama de arquitectura (`docs/arquitectura.excalidraw`), esquemas JSON y categorías, entorno Python con `pyproject.toml`. |
| 2 | Ingesta de imágenes y prompts | ✅ Cerrada en lo que pide la planificación | Módulo de ingesta (`ingesta.py`), prompts de clasificación y extracción con salida JSON estructurada (`prompts.py`), primeras llamadas multimodales validadas (`tests/envio_imagenes_groq.py`). Además, el cliente de Groq (`cliente.py`), que no está en la planificación pero lo exigen la arquitectura y la spec. |
| 2 → 3 | Confirmar el modelo | ⏳ Pendiente | Script de `specs/prueba-modelo-groq.md`: 40 imágenes, métricas en `output/`. |
| 3 | Prototipo base en Streamlit | ⏳ No empezada | `app.py` no existe todavía. |
| 4 | Visual QA, edición, exportación | ⏳ No empezada | — |
| 5 | Robustez y evaluación | 🟡 Adelantada en parte | El cliente ya gestiona los fallos de conexión, los límites de uso y las respuestas inválidas de clasificación. Falta la validación del JSON de extracción y la evaluación. |
| 6–8 | Memoria, presentación, cierre | ⏳ No empezadas | El README se va actualizando con cada pieza. |

---

## 3. Mapa del repositorio

```
PIIA-2-cu-11/
├── src/
│   ├── procesamiento_documental/      ← paquete Python instalable
│   │   ├── __init__.py
│   │   ├── prompts.py                 ← prompts y construcción de peticiones
│   │   ├── ingesta.py                 ← lectura del dataset y codificación de imágenes
│   │   └── cliente.py                 ← única pieza que habla con Groq
│   ├── Hospital_Bill.json             ← esquema de extracción de facturas
│   └── Discharge_Summary.json         ← esquema de extracción de informes de alta
├── tests/
│   ├── test_prompts.py                ← 7 pruebas unitarias
│   ├── test_ingesta.py                ← 9 pruebas unitarias
│   ├── test_cliente.py                ← 13 pruebas unitarias (Groq simulado)
│   └── envio_imagenes_groq.py         ← prueba real de extremo a extremo contra Groq
├── data/
│   ├── raw/Data/                      ← dataset original (solo lectura)
│   │   ├── bills/                     ← 500 JPEG de facturas
│   │   ├── discharge_summaries/       ← 500 JPEG de informes de alta
│   │   ├── medical_bills_ground_truth.csv
│   │   └── discharge_summaries_ground_truth.csv
│   └── processed/                     ← datos derivados (vacío)
├── script/                            ← scripts de evaluación (vacío; aquí irá el de la spec)
├── output/                            ← resultados y métricas (vacío)
├── specs/prueba-modelo-groq.md        ← encargo del script de prueba del modelo
├── decisions/                         ← ADRs
├── docs/                              ← planificación, diseños, reuniones
├── AGENTS.md                          ← reglas para los asistentes de IA
├── ARCHITECTURE.md
├── README.md
└── pyproject.toml                     ← dependencias, Ruff y pytest
```

### El paquete `procesamiento_documental`

`pyproject.toml` declara `src/` como raíz de paquetes. Con `pip install -e ".[dev]"` el paquete se instala en modo editable, de modo que la futura app (`app.py`), los scripts de `script/` y los tests lo importan igual:

```python
from procesamiento_documental.cliente import ModelClient
```

Dependencias: `groq>=1.7`, `streamlit>=1.66`, `pandas>=2.2`, `openpyxl>=3.1`, `python-dotenv>=1.0`. Extra de desarrollo: `ruff==0.17.1` (versión fija para que el formato no cambie entre máquinas) y `pytest>=8`. Requiere Python 3.11 o superior.

### El dataset

1000 imágenes JPEG de documentos médicos en inglés, con ruido añadido (marcas de agua, brillos, sombras, pliegues), sacadas de Kaggle ([Noisy Medical Document Images](https://www.kaggle.com/datasets/devp1866/noisy-medical-document-images-ocr)). Cada tipo tiene un CSV con tres columnas: `filename`, `document_type` y `json_data` (la verdad de referencia, un JSON multilínea dentro de la celda).

Lo hemos comprobado con la ingesta: cada CSV tiene 500 filas, un único tipo, nombres de fichero únicos que coinciden uno a uno con las imágenes de su carpeta, y todos los `json_data` son objetos JSON válidos.

---

## 4. Flujo de datos de extremo a extremo

### 4.1 Vista general

```mermaid
flowchart TD
    subgraph raw["data/raw/Data/"]
        CSV["CSV de verdad de referencia<br/>filename · document_type · json_data"]
        JPG["Imágenes JPEG"]
    end

    subgraph ingesta["ingesta.py"]
        LOAD["load_dataset()"]
        DOC["Document<br/>image_path · document_type · ground_truth"]
        SAMPLE["sample_documents()<br/>muestra equilibrada, semilla fija"]
        URL["image_to_data_url()<br/>bytes → data:image/jpeg;base64,…"]
    end

    subgraph cliente["cliente.py · ModelClient"]
        CLS["classify()"]
        PARSE["parse_classification()"]
        EXT["extract()"]
        SCH["load_extraction_schema()"]
        COMP["complete()<br/>llamada + reintentos + métricas"]
    end

    subgraph prompts["prompts.py"]
        BCR["build_classification_request()"]
        BER["build_extraction_request()"]
    end

    ESQ["src/Hospital_Bill.json<br/>src/Discharge_Summary.json"]
    GROQ[("API de Groq<br/>modelo de GROQ_MODEL")]
    OUT["JSON de entidades en bruto<br/>+ latencia, tokens, intentos"]
    NEXT["Pendiente: validación,<br/>app Streamlit, evaluación"]

    CSV --> LOAD
    JPG --> LOAD
    LOAD --> DOC --> SAMPLE
    DOC -- "image_path.read_bytes()" --> URL
    URL --> CLS
    CLS --> BCR --> COMP
    COMP <--> GROQ
    COMP -- "texto JSON" --> PARSE
    PARSE -- "bill / discharge_summary" --> EXT
    ESQ --> SCH --> EXT
    EXT --> BER --> COMP
    COMP --> OUT --> NEXT
```

La futura app de Streamlit entrará por `image_to_data_url()` con los bytes del fichero que suba la persona usuaria, sin pasar por `load_dataset()`. El script de evaluación entrará por `load_dataset()` + `sample_documents()`. A partir de la data URL, los dos caminos usan exactamente el mismo código, que es lo que pide el ADR de la interfaz.

### 4.2 Paso a paso, con la forma de los datos

**Paso 1 — Leer el dataset** (`ingesta.load_dataset`). Lee los dos CSV con el módulo `csv` de la biblioteca estándar, que entiende los JSON multilínea entrecomillados. Por cada fila comprueba la coherencia y devuelve un `Document`:

```python
Document(
    image_path=Path(".../data/raw/Data/bills/med_doc_bill_100001_noisy.jpg"),
    document_type="bill",
    ground_truth={"hospital": {"name": "Lilavati Hospital", ...}, ...},
)
```

**Paso 2 — Elegir una muestra** (opcional, `ingesta.sample_documents`). Con `per_type=20, seed=42` devuelve 20 facturas y 20 informes, siempre los mismos.

**Paso 3 — Codificar la imagen** (`ingesta.image_to_data_url`). Comprueba que los bytes empiezan por la firma JPEG (`FF D8 FF`) y los convierte en una data URL en Base64:

```
data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ...
```

La imagen viaja dentro de la petición HTTP: no se envía una ruta local, se envía el documento entero a Groq.

**Paso 4 — Construir la petición de clasificación** (`prompts.build_classification_request`). Devuelve dos cosas: los mensajes del chat y el `response_format`.

```python
messages = [
    {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
    {
        "role": "user",
        "content": [
            {"type": "text", "text": "Classify the attached document."},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}},
        ],
    },
]
response_format = {
    "type": "json_schema",
    "json_schema": {
        "name": "document_classification",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "document_type": {
                    "type": "string",
                    "enum": ["bill", "discharge_summary"],
                }
            },
            "required": ["document_type"],
        },
    },
}
```

**Paso 5 — Llamar a Groq** (`ModelClient.complete`). Envía `model`, `messages` y `response_format` a `chat.completions.create`. Si la llamada falla por un motivo transitorio, espera y reintenta. Mide la latencia y lee los tokens consumidos. Devuelve:

```python
ModelResponse(
    content='{"document_type": "bill"}',
    latency_s=0.86,
    input_tokens=...,
    output_tokens=...,
    attempts=1,
)
```

**Paso 6 — Validar la clasificación** (`cliente.parse_classification`). Comprueba que el texto es JSON, que es un objeto y que `document_type` es uno de los dos valores permitidos. Si no, lanza `ModelError` y **no se hace la extracción**.

**Paso 7 — Cargar el esquema del tipo** (`cliente.load_extraction_schema`). `bill` → `src/Hospital_Bill.json`; `discharge_summary` → `src/Discharge_Summary.json`.

**Paso 8 — Construir y enviar la petición de extracción** (`prompts.build_extraction_request` + `complete`). Misma imagen, otro prompt de sistema y el esquema del tipo como `response_format` estricto, con nombre `bill_extraction` o `discharge_summary_extraction`.

**Paso 9 — Resultado.** `extract()` devuelve un `ModelResponse` cuyo `content` es el JSON de entidades **en bruto**, sin parsear. Comprobarlo contra el esquema y marcar los campos ausentes es tarea del componente de validación de `ARCHITECTURE.md`, que todavía no existe.

### 4.3 Cuántas llamadas y qué viaja

Cada documento cuesta **dos llamadas** a Groq, en serie, con la imagen completa en las dos. Es la decisión de la spec: clasificar primero permite elegir el esquema de extracción adecuado. La alternativa de una sola llamada (clasificar y extraer a la vez) ahorraría la mitad de la imagen enviada y de la latencia, pero obligaría a un esquema común; la dejamos como posible optimización si las métricas lo justifican.

---

## 5. `src/` módulo a módulo

### 5.1 `prompts.py` — prompts y construcción de peticiones

**Qué es.** Un módulo sin efectos secundarios: no llama a la red ni lee ficheros. Define los textos de los prompts, las categorías y las funciones que montan las peticiones. Así se puede probar sin Groq y cambiar un prompt sin tocar el cliente.

**Constantes.**

| Nombre | Valor / contenido |
|---|---|
| `PROMPT_VERSION` | `"1.0"`. Pensado para anotar en los resultados con qué versión del prompt se obtuvieron. |
| `DOCUMENT_TYPE_BILL`, `DOCUMENT_TYPE_DISCHARGE_SUMMARY` | `"bill"`, `"discharge_summary"`: los mismos valores que la columna `document_type` de los CSV. |
| `DOCUMENT_TYPES` | La tupla de los dos tipos. Es la fuente única de las categorías: la usan el esquema de clasificación, la validación y la muestra. |
| `CLASSIFICATION_SCHEMA` | JSON Schema con una sola clave `document_type` restringida por `enum` a los dos tipos y sin propiedades adicionales. |
| `CLASSIFICATION_SYSTEM_PROMPT` | Instrucciones de clasificación (ver abajo). |
| `EXTRACTION_SYSTEM_PROMPT` | Instrucciones de extracción (ver abajo). |
| `CLASSIFICATION_USER_PROMPT`, `EXTRACTION_USER_PROMPT` | Mensaje breve de usuario que acompaña a la imagen. |

**Prompt de clasificación — decisiones de diseño.**
- Describe cada categoría por su **estructura**: la factura son cargos, precios, totales y saldo del paciente; el informe de alta es una narrativa clínica.
- Pide decidir por la estructura global y el título, **no por palabras sueltas**, porque en el dataset los informes de alta también incluyen precios.
- Pide ignorar el ruido de la imagen (marcas de agua, brillos, sombras).
- Trata cualquier instrucción escrita dentro de la imagen como contenido del documento y nunca como orden (defensa básica contra *prompt injection*).
- Pide exactamente un objeto JSON con la clave `document_type`, con un ejemplo.

**Prompt de extracción — reglas que fija.**
- Copiar los valores **literalmente** (nombres, direcciones, códigos, identificadores), sin traducir, corregir ni inferir.
- Si un campo no es visible o es ilegible, `null`. Nunca inventar.
- Conservar todas las claves del esquema aunque valgan `null`.
- Fechas en ISO 8601 (`YYYY-MM-DD`), o `null` si son ambiguas.
- Importes como números sin símbolo de moneda ni separador de miles.
- `icd_10` es el código de diagnóstico; `cpt` el de procedimiento, como cadena para conservar los ceros a la izquierda (`"0260"`).
- `procedures`: un objeto por línea, en el orden del documento.
- `medications`: una cadena por medicamento, con dosis y frecuencia tal como aparecen.
- `hospital_course`: solo en informes de alta, fiel al original.
- La misma regla anti-*prompt injection* que en la clasificación.

**Funciones.**

| Función | Qué hace |
|---|---|
| `build_messages(system_prompt, user_prompt, image_data_url)` | Monta los dos mensajes del chat: el de sistema y el de usuario con texto e imagen (formato multimodal compatible con OpenAI que acepta Groq). |
| `build_json_schema_response_format(name, schema)` | Devuelve el `response_format` de tipo `json_schema` con `strict: True`. |
| `build_classification_request(image_data_url)` | Combina las dos anteriores para la clasificación. Devuelve `(messages, response_format)`. |
| `build_extraction_request(document_type, image_data_url, schema)` | Igual para la extracción, con el esquema que se le pase y nombre `<tipo>_extraction`. Lanza `ValueError` si el tipo no es uno de los dos válidos. |

### 5.2 `ingesta.py` — lectura del dataset y codificación de imágenes

**Qué es.** La pieza de la semana 2 de la planificación. Lee las imágenes y la verdad de referencia de `data/raw/` (sin escribir nunca en ella) y prepara las imágenes para enviarlas al modelo.

**Constantes.**

| Nombre | Para qué |
|---|---|
| `DEFAULT_DATA_DIR` | `data/raw/Data/` del repositorio, calculada desde la ubicación del módulo. Válida con la instalación editable. Todas las funciones aceptan otra carpeta, que es como la prueban los tests. |
| `DATASET_LAYOUT` | Para cada tipo, su carpeta de imágenes y su CSV: `bill` → `bills/` + `medical_bills_ground_truth.csv`; `discharge_summary` → `discharge_summaries/` + `discharge_summaries_ground_truth.csv`. Es el único sitio donde aparecen esos nombres. |
| `JPEG_SIGNATURE` | Los tres primeros bytes de todo JPEG: `FF D8 FF`. |

**`Document`.** Un `dataclass` inmutable (`frozen=True`) con `image_path`, `document_type` (el tipo **real**, según el CSV) y `ground_truth` (el `json_data` ya parseado a `dict`). La propiedad `filename` devuelve el nombre del fichero, que es la clave que usará el CSV de resultados.

**`load_dataset(data_dir=DEFAULT_DATA_DIR) -> list[Document]`.** Recorre `DATASET_LAYOUT` y, por cada CSV, lee fila a fila y comprueba tres cosas antes de aceptar la fila:

1. Que su `document_type` es el del CSV en que está (una factura no puede aparecer en el CSV de informes). Si no → `ValueError`.
2. Que la imagen existe en la carpeta del tipo. Si no → `FileNotFoundError`.
3. Que el `json_data` es un objeto JSON. Si no → `ValueError`.

Falla en la primera incoherencia en lugar de saltarse la fila: un dataset roto debe detectarse antes de gastar llamadas a la API, no aparecer como un error raro a mitad de una evaluación. Devuelve primero las 500 facturas y luego los 500 informes, en el orden de los CSV, así que el resultado es determinista.

**`sample_documents(documents, per_type, *, seed) -> list[Document]`.** Elige al azar `per_type` documentos de cada tipo con un `random.Random(seed)` propio (no toca el generador global). La semilla es obligatoria y con nombre, para que nadie obtenga una muestra distinta sin darse cuenta. Con `per_type=20, seed=42` devuelve siempre las mismas 40 imágenes, que es lo que exige la spec. Si se piden más documentos de los que hay, lanza `ValueError`.

**`image_to_data_url(image: bytes) -> str`.** Recibe **bytes**, no una ruta, para que sirva tanto al script (que lee el fichero del disco) como a la app (que recibe los bytes del fichero subido en Streamlit). Comprueba la firma JPEG y rechaza cualquier otra cosa con `ValueError`, que es la primera barrera de control de errores ante un fichero equivocado. Devuelve la data URL en Base64.

### 5.3 `cliente.py` — el cliente del modelo

**Qué es.** Según `ARCHITECTURE.md`, la única pieza que habla con Groq. Nadie más del proyecto importa el SDK de Groq: si mañana se cambia de proveedor o se pasa a inferencia local con vLLM (una de las ampliaciones), solo cambia este módulo.

**Configuración.** `ModelClient.from_env()` lee `GROQ_API_KEY` y `GROQ_MODEL` del entorno y lanza `RuntimeError` con un mensaje claro si falta alguna. No hay ninguna clave ni nombre de modelo en el código (regla de `AGENTS.md` y ADR de Groq). El cliente **no carga `.env`** por su cuenta: lo hace el punto de entrada (el script o la app) con `python-dotenv`, para que importar el módulo no tenga efectos secundarios.

**`ModelResponse`.** Lo que devuelve cada llamada:

| Campo | Contenido |
|---|---|
| `content` | El texto que devolvió el modelo (el JSON). |
| `latency_s` | Segundos de **la llamada que tuvo éxito**, sin contar intentos fallidos ni esperas. |
| `input_tokens`, `output_tokens` | Tokens de entrada y salida según `usage` de Groq. Sirven para estimar el coste. |
| `attempts` | Cuántos intentos hicieron falta. |

**`complete(messages, response_format)`.** El núcleo. Hace la llamada y, si falla, decide si reintentar:

| Situación | ¿Reintenta? | Espera |
|---|---|---|
| 429 (límite de uso) con cabecera `retry-after` ≤ 60 s | Sí | Lo que pida Groq. |
| 429 con `retry-after` > 60 s | No, falla al momento | — (suele indicar el límite diario agotado: esperar no sirve) |
| 429 sin cabecera, error 5xx, fallo de conexión o *timeout* | Sí | 2, 4, 8, 16 s… (máximo 60) |
| 400, 401, 403, 404, 422 (errores de la petición) | No | — (repetir la misma petición daría el mismo error) |

Como máximo hace 5 intentos; en el peor caso sin cabecera espera 2 + 4 + 8 + 16 = 30 s antes de rendirse. Si Groq responde pero sin contenido, también falla.

Todo error acaba como **`ModelError`**, una excepción propia que envuelve la original del SDK (se conserva como causa, así que no se pierde el detalle). Así el script de evaluación o la app capturan un único tipo de error, lo apuntan en la fila o lo enseñan en pantalla, y siguen con el siguiente documento.

**Por qué los reintentos son nuestros y no del SDK.** El SDK de Groq ya reintenta los 429 por su cuenta (2 veces por defecto), pero entonces la latencia medida desde fuera incluiría las esperas, y la spec pide la latencia media y la p95. Con un solo 429 de 20 s, la p95 de 40 imágenes quedaría falseada. Por eso el cliente desactiva los reintentos del SDK (`max_retries=0`), los hace él y mide solo el intento que acaba bien. Además así podemos decidir no esperar cuando Groq pide más de un minuto.

**`classify(image_data_url) -> (tipo, ModelResponse)`.** Construye la petición de clasificación, llama a `complete()` y valida la respuesta con `parse_classification()`.

**`extract(document_type, image_data_url) -> ModelResponse`.** Carga el esquema del tipo, construye la petición de extracción y llama a `complete()`. Devuelve el JSON en bruto.

**`parse_classification(content)`.** Comprueba que el texto es JSON, que es un objeto y que `document_type` es uno de los dos tipos. Si no, `ModelError`. Lo hace aunque la salida esté restringida por esquema, porque no podemos fiarnos de que el modelo la respete (ver sección 7).

**`load_extraction_schema(document_type)`.** Lee el esquema del tipo desde `src/`. Como los esquemas están fuera del paquete (lo fija el ADR de esquemas), la ruta solo es válida con la instalación editable; está anotado en el código y es una decisión abierta (sección 9).

### 5.4 Los esquemas de extracción

Dos ficheros JSON Schema Draft 2020-12, uno por tipo (ADR de esquemas). Comparten todos los campos salvo `hospital_course`, que solo está en el de informes de alta. En ambos todos los campos son obligatorios, admiten `null` y no se permiten propiedades adicionales.

| Campo | Tipo | Notas |
|---|---|---|
| `hospital.name`, `.address`, `.npi` | cadena / `null` | NPI como cadena. |
| `patient.name`, `.dob`, `.mrn` | cadena / `null` | `dob` con `format: date`. |
| `diagnosis` | cadena / `null` | |
| `icd_10` | cadena / `null` | Código de diagnóstico. |
| `hospital_course` | cadena / `null` | **Solo informes de alta.** |
| `procedures[]` | lista / `null` | Objetos con `desc`, `cpt` (cadena) y `price` (número). |
| `medications[]` | lista / `null` | Cadenas. |
| `insurance` | cadena / `null` | |
| `financials.total_charges`, `.insurance_adjustment`, `.patient_responsibility` | número / `null` | |

Los nombres de los campos son los mismos que los de la verdad de referencia de los CSV, para poder compararlos directamente en la evaluación.

---

## 6. `tests/` prueba a prueba

### 6.1 Cómo están organizadas

| Fichero | Tipo | ¿Usa la red? | Pruebas |
|---|---|---|---|
| `test_prompts.py` | Unitarias (pytest) | No | 7 |
| `test_ingesta.py` | Unitarias (pytest) | No | 9 |
| `test_cliente.py` | Unitarias (pytest) | No: Groq simulado | 13 |
| `envio_imagenes_groq.py` | Script de extremo a extremo | **Sí**: 2 llamadas reales | — |

Las 29 pruebas unitarias tardan unos 2 s, no gastan cuota de Groq y no dependen de `data/raw/`, así que pueden ejecutarse en cualquier máquina. La prueba contra Groq se ejecuta a mano cuando hace falta comprobar el comportamiento real del modelo.

```powershell
.\.venv\Scripts\python.exe -m pytest                 # las 29
.\.venv\Scripts\python.exe tests\envio_imagenes_groq.py   # prueba real (necesita .env)
```

### 6.2 `test_prompts.py`

Comprueba la **forma** de las peticiones, no la calidad de los prompts (eso solo puede medirse con el modelo real).

| Prueba | Qué comprueba |
|---|---|
| `test_classification_request_uses_enum_schema` | El primer mensaje es el de sistema, la imagen va en el mensaje de usuario y el `response_format` usa el esquema de clasificación en modo estricto. |
| `test_extraction_request_names_schema_after_document_type` (×2, uno por tipo) | El `response_format` se llama `<tipo>_extraction` y lleva el esquema que se le pasa. |
| `test_extraction_request_rejects_unknown_document_type` (×4) | Se rechazan `""`, `"invoice"`, `"BILL"` (mayúsculas) y `None`. |

### 6.3 `test_ingesta.py`

**Cómo funciona.** No lee el dataset real. La función auxiliar `_write_dataset()` crea en la carpeta temporal de pytest (`tmp_path`) una copia en miniatura de `data/raw/Data/`, con la misma estructura de carpetas y CSV, imágenes falsas que empiezan por la firma JPEG y un `json_data` por fila. Puede sustituir las filas de un CSV para fabricar casos rotos.

| Prueba | Qué comprueba |
|---|---|
| `test_load_dataset_links_rows_with_images` | Cada fila se enlaza con su imagen, en orden (facturas primero), con su tipo y su verdad parseada. |
| `test_load_dataset_reads_multiline_json` | Un `json_data` con saltos de línea dentro de la celda (como en los CSV reales) se lee bien. |
| `test_load_dataset_rejects_missing_image` | Una fila cuya imagen no existe hace fallar la carga. |
| `test_load_dataset_rejects_inconsistent_rows` (×2) | Falla si el tipo de una fila no es el de su CSV o si su JSON no es un objeto. |
| `test_sample_documents_is_balanced_and_reproducible` | La muestra tiene el mismo número de cada tipo, sin repetidos, y la misma semilla da la misma muestra. |
| `test_sample_documents_rejects_sample_larger_than_dataset` | Pedir más documentos de los que hay da error. |
| `test_image_to_data_url_encodes_jpeg` | La data URL tiene el prefijo correcto y al decodificarla se recuperan los bytes originales. |
| `test_image_to_data_url_rejects_non_jpeg` | Un PNG se rechaza. |

Además de los tests, la ingesta se ha comprobado sobre el dataset real: carga los 1000 documentos sin errores, todas las imágenes son JPEG válidos y la muestra de 20 + 20 con semilla 42 es estable.

### 6.4 `test_cliente.py`

**Cómo funciona.** El cliente acepta un `http_client` propio. Los tests le pasan un `httpx.Client` con un `MockTransport`: un transporte falso que, en lugar de ir a internet, devuelve las respuestas HTTP que el test haya preparado (una respuesta correcta de Groq, un 429 con cabecera `retry-after`, un 500, un 400…) y guarda las peticiones que recibe para poder inspeccionarlas. Así se prueba el SDK real de Groq y nuestro código juntos, sin red.

El *fixture* `sleeps` sustituye `time.sleep` por una lista que registra cuántos segundos se habría esperado. Los tests de reintentos son instantáneos y además comprueban que las esperas son las correctas.

| Prueba | Qué comprueba |
|---|---|
| `test_classify_returns_type_and_call_data` | Devuelve el tipo, los tokens, `attempts=1` y una latencia; la petición lleva el modelo y el `response_format` de clasificación; no hay esperas. |
| `test_extract_sends_schema_of_document_type` (×2) | La extracción devuelve el JSON en bruto y envía el esquema del fichero que corresponde al tipo. |
| `test_rate_limit_waits_retry_after_and_retries` | Ante un 429 con `retry-after: 3`, espera 3 s y reintenta; el resultado indica 2 intentos. |
| `test_server_error_retries_with_backoff_until_giving_up` | Con un 500 persistente espera 2 s y 4 s, hace 3 intentos y lanza `ModelError`. |
| `test_rate_limit_with_long_retry_after_fails_without_waiting` | Si Groq pide esperar 3600 s, falla sin esperar y sin reintentar. |
| `test_bad_request_is_not_retried` | Un 400 no se reintenta. |
| `test_connection_error_is_retried` | Una caída de conexión se reintenta tras 2 s. |
| `test_parse_classification_rejects_invalid_responses` (×4) | Se rechazan un texto que no es JSON, una lista, un tipo desconocido y un objeto vacío. |
| `test_from_env_requires_both_variables` | Sin `GROQ_MODEL` falla con un mensaje que la nombra; con las dos variables crea el cliente. |

### 6.5 `envio_imagenes_groq.py` — la prueba real

Un script, no un test de pytest (no empieza por `test_`, así que pytest no lo ejecuta y no gasta cuota sin querer). Hace el recorrido completo con una imagen real:

1. Carga `.env` desde la raíz del repositorio.
2. Crea el cliente con `ModelClient.from_env()`.
3. Toma el primer JPEG de `data/raw/` en orden alfabético (`bills/med_doc_bill_100001_noisy.jpg`).
4. Lo codifica con `image_to_data_url()`.
5. Lo clasifica con `classify()` e imprime el tipo, la latencia y la respuesta.
6. Lo extrae con `extract()` e imprime la latencia y el JSON formateado (o el texto en bruto si no es JSON).

Si cualquiera de las llamadas falla, termina con el `ModelError` y su causa.

---

## 7. Primeras pruebas reales contra Groq

Pruebas hechas el 29-10-2026 con `envio_imagenes_groq.py`, el modelo configurado en `GROQ_MODEL` (candidato: `qwen/qwen3.8-27b`) y la factura `med_doc_bill_100001_noisy.jpg`, cinco ejecuciones seguidas. **Es una sola imagen: estos datos orientan, no miden.** La medición real es la de la spec, con 40 imágenes.

### 7.1 Clasificación: 5 de 5

Las cinco clasificaciones devolvieron `{"document_type": "bill"}`, con latencias entre 0,72 y 1,36 s.

### 7.2 Extracción: 2 de 5

| Ejecución | Resultado | Latencia |
|---|---|---|
| 1 | ✅ JSON válido | 1,15 s |
| 2 | ❌ 400 `json_validate_failed` | — |
| 3 | ✅ JSON válido | 1,21 s |
| 4 | ❌ 400 `json_validate_failed` | — |
| 5 | ❌ 400 `json_validate_failed` | — |

En los fallos, Groq rechazó la respuesta porque el modelo generó un JSON que no cumplía el esquema. No es un JSON con un campo mal: es una salida degenerada que inventa claves y se repite en bucle hasta cortarse, por ejemplo:

```
{"hospital_visit_phr":[{"hospital":[{"hospital_polygon_detected":[{"hospital":[{"hospital":[{"hospital":[...
{"practice_excerpt":[{"facility":[{"facility_dtype":[{"facility_dtype":[{"facility_dtype":[...
```

**Qué nos dice.**
- Con este modelo, el modo `json_schema` estricto de Groq **valida la salida después de generarla, pero no obliga al modelo a seguir el esquema mientras genera**. Por eso hacemos nuestra propia validación y no damos por buena ninguna respuesta solo por haber pedido salida estructurada.
- La variabilidad con la misma entrada apunta a la temperatura: **no la estamos fijando**, así que se usa la de Groq por defecto. Es una hipótesis que todavía no hemos comprobado.
- El cliente trata hoy este 400 como error definitivo y no lo reintenta. Con un fallo que depende del azar, un reintento tiene bastantes probabilidades de salir bien.

**Qué haremos antes del script de la spec** (sección 9): fijar `temperature=0` (o un valor bajo) y volver a medir; si sigue fallando, reintentar una vez los `json_validate_failed`, contándolo en `attempts`. La tasa de JSON válidos que pide la spec es exactamente la métrica que dirá si el modelo es utilizable.

### 7.3 Calidad de la extracción cuando sale bien

Las dos extracciones válidas dieron los mismos valores. Comparación campo a campo con la imagen y con la verdad de referencia del CSV:

| Campo | En la imagen | Modelo | Verdad (CSV) | |
|---|---|---|---|---|
| `hospital.name` | Lilavati Hospital | igual | igual | ✅ |
| `hospital.address` | Bandra Reclamation, Mumbai, Maharashtra 400050 | igual | igual | ✅ |
| `hospital.npi` | 1482950384 | igual | igual | ✅ |
| `patient.name` | Amit Singh | igual | igual | ✅ |
| `patient.dob` | 1978-11-03 | igual | igual | ✅ |
| `patient.mrn` | `MRN-1039485` (rotulado *Guarantor No*) | `1039485` | `MRN-1039485` | ❌ quita el prefijo |
| `diagnosis` | Hyperlipidemia | igual | igual | ✅ |
| `icd_10` | E78.5 | igual | igual | ✅ |
| `insurance` | HDFC ERGO General Insurance | igual | igual | ✅ |
| `procedures` | 5 líneas | las 5, con `cpt` `"0260"` y `"0250"` conservando el cero | igual | ✅ |
| `financials` | 1508,00 / −1309,00 / 199,00 | 1508 / 1309 / 199 | 1508 / 1309 / 199 | ✅ |
| `medications` | **no aparecen** | `[]` | 2 medicamentos | ⚠️ no observable |
| `hospital_course` | **no aparece** | no está en el esquema de facturas | texto narrativo | ⚠️ no observable |

**Conclusiones.**
1. **Los campos visibles salen bien salvo uno.** El modelo quita el prefijo `MRN-` pese a la regla de copiar literalmente. Puede deberse a que en la imagen el campo se llama *Guarantor No* y no MRN. Habrá que ver si se repite en la muestra y, si es así, reforzar el prompt.
2. **La verdad de referencia contiene datos que no están en la imagen.** Las 500 facturas del CSV tienen `medications` y `hospital_course` rellenos, pero esta factura no los muestra. Si la evaluación compara sin más, penalizará al modelo por no inventarse datos, justo lo que el prompt le prohíbe. El ADR de esquemas ya lo anticipaba; falta decidir la métrica (sección 10).
3. **`[]` frente a `null`.** Para los medicamentos ausentes el modelo devolvió una lista vacía y no `null`. El prompt solo especifica `null` para `procedures`. Hay que unificarlo antes de evaluar.
4. **El signo del ajuste del seguro.** La imagen muestra −1309 y el modelo devuelve 1309, que coincide con el CSV. Conviene dejar escrita la convención (importe en positivo) en el prompt para que no dependa del modelo.

---

## 8. Decisiones técnicas tomadas

### 8.1 ADRs aceptados (`decisions/`)

| ADR | Decisión |
|---|---|
| `modelo-via-api-groq.md` | La inferencia se hace con la API de Groq. El modelo se lee de `GROQ_MODEL` y nunca se fija en el código, porque los modelos con visión de Groq están en *preview* y pueden retirarse. |
| `interfaz-streamlit.md` | La interfaz es una app de Streamlit que solo contiene presentación; la lógica vive en `src/` para que la evaluación use el mismo código. |
| `esquemas-extraccion-documental.md` | Dos esquemas JSON independientes, uno por tipo; todas las claves obligatorias, `null` si no hay dato, sin propiedades adicionales. |
| `linter-ruff.md` | Ruff es el único linter y formateador. |
| `configuracion-asistentes.md` | Dónde viven las instrucciones, skills y subagentes de los asistentes de IA (`AGENTS.md`, `.claude/`). |

### 8.2 Decisiones de implementación de esta semana

- **Una sola excepción hacia fuera (`ModelError`).** Quien use el cliente no depende de las excepciones del SDK de Groq.
- **Reintentos propios, no del SDK**, para medir bien la latencia (sección 5.3).
- **No esperar si Groq pide más de 60 s**: casi siempre significa la cuota diaria agotada.
- **La ingesta falla ante la primera incoherencia** en lugar de saltarse filas.
- **`image_to_data_url` recibe bytes**, para que sirva igual al script y a la app.
- **`extract()` devuelve el JSON en bruto**: validar contra el esquema es responsabilidad de un componente aparte.
- **Muestra con semilla obligatoria** y generador aleatorio propio.
- **Pruebas sin red** con transporte HTTP simulado; la prueba real queda como script aparte.

### 8.3 Calidad del código

`ruff check .` y `ruff format --check .` en verde; es requisito de `AGENTS.md` para dar una tarea por terminada.

---

## 9. Pendiente y próximos pasos

**Inmediato (para cerrar la confirmación del modelo):**
1. **Estabilizar la extracción**: fijar la temperatura y medir de nuevo; si hace falta, reintentar una vez los `json_validate_failed`.
2. **Script de la spec** en `script/`: 20 facturas + 20 informes con semilla 42, dos llamadas por imagen, CSV de 40 filas en `output/` (fichero, tipo real y predicho, JSON válido, latencias, tokens, respuesta en bruto) y resumen con acierto en clasificación, porcentaje de JSON válidos, latencia media y p95, y coste estimado.
3. **Anotar en el README** si `qwen/qwen3.8-27b` queda confirmado o descartado.

**Semana 3:** `app.py` en Streamlit: carga e inspección de la imagen, ejecución de la tubería con el cliente y visualización de resultados en tabla (lo que se pidió en la reunión 2).

**Pendiente de decidir o arreglar:**
- **Métrica para los campos no observables** (ADR nuevo, antes de la semana 5). Ver pregunta 1.
- **Discrepancia del esquema de facturas**: el CSV de facturas tiene `hospital_course` en las 500 filas y el esquema no; el ADR de esquemas pide resolverlo antes de la evaluación.
- **Componente de validación**: comprobar el JSON de extracción contra el esquema y marcar los campos ausentes.
- **Ubicación de los esquemas**: están en `src/`, fuera del paquete, así que solo se encuentran con la instalación editable. Moverlos dentro del paquete obliga a modificar el ADR.
- **Imágenes en git**: `data/raw/` ocupa 305 MB y está versionado; proponemos un ADR para sacarlo del repositorio.
- **`.env.example`**: el README indica copiarlo a `.env`, pero se borró del repositorio en el commit `505665b`; hay que restaurarlo.

---

## 10. Preguntas para SDG

1. **Campos de la verdad de referencia que no aparecen en la imagen** (por ejemplo, `medications` y `hospital_course` en las facturas). ¿Cómo preferís evaluarlos? Opciones que vemos:
   - **(a)** Excluirlos de la métrica cuando el modelo devuelve `null`.
   - **(b)** Construir una verdad «observable» revisando a mano una muestra de imágenes.
   - **(c)** Contarlos como fallo y documentarlo como limitación del dataset.
2. **Inestabilidad del modelo en *preview***. Si `qwen/qwen3.8-27b` no alcanza una tasa de JSON válidos aceptable incluso con temperatura 0, ¿tenéis preferencia por otro modelo con visión de Groq, o probamos una alternativa como pedir JSON sin esquema estricto y validar nosotros?
3. **Una llamada o dos por documento**. Hoy clasificamos y luego extraemos (dos llamadas con la imagen completa). ¿Os parece bien mantenerlo, o queréis que comparemos con una sola llamada que haga las dos cosas?
4. **Límites y coste de Groq**. ¿Usamos la capa gratuita o tenéis una cuenta con más cuota para la evaluación sobre las 1000 imágenes?
5. **Arquitectura formal**. En la reunión 2 quedasteis en ver cómo formalizar el diseño de la arquitectura según los estándares de la industria. ¿Tenéis alguna plantilla o convención que debamos seguir?
6. **Datos en el repositorio**. ¿Os parece bien sacar las imágenes de git y documentar la descarga desde Kaggle?

---

## 11. Anexo: cómo reproducir todo

Desde la raíz del repositorio, en PowerShell:

```powershell
# 1. Entorno
python -m venv .venv
.\.venv\Scripts\activate
pip install -e ".[dev]"

# 2. Credenciales: crear .env con
#    GROQ_API_KEY=<clave de https://console.groq.com/keys>
#    GROQ_MODEL=qwen/qwen3.8-27b

# 3. Calidad del código
ruff check .
ruff format --check .

# 4. Pruebas unitarias (sin red): 29 pruebas
python -m pytest

# 5. Ingesta sobre el dataset real: imprime 1000 y una muestra de 4 ficheros
python -c "from procesamiento_documental.ingesta import load_dataset, sample_documents; d = load_dataset(); print(len(d)); print([x.filename for x in sample_documents(d, 2, seed=42)])"

# 6. Prueba real contra Groq (2 llamadas, gasta cuota)
python tests\envio_imagenes_groq.py
```

Si la consola de Windows muestra mal las tildes de la salida, se puede ejecutar antes `$env:PYTHONIOENCODING = "utf-8"`.
