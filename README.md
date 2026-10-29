# Sistema de procesamiento documental mediante IA

> Proyecto Integrador de IA II · Grado en Inteligencia Artificial · USC · Curso 2026/27
> Caso de uso CU-11, propuesto por SDG Group

> **Estado:** en fase inicial. Hay utilidades para probar la API y los prompts; la aplicación todavía no está implementada.

## Qué es

Una herramienta web en Streamlit que procesa imágenes de documentos médicos con un modelo de IA multimodal, sin entrenarlo para esta tarea. Resuelve dos casos de uso sobre los mismos documentos:

- **Clasificación documental:** identificar si el documento es una factura médica o un informe de alta hospitalaria.
- **Detección de entidades:** extraer sus datos (hospital, paciente, diagnóstico, procedimientos, medicación, importes…) a un JSON estructurado.

La persona usuaria carga un documento, ve el resultado, puede corregirlo y lo exporta.

## Motivación

Las organizaciones dedican mucho trabajo manual a leer, clasificar y transcribir los datos de sus documentos. Es una tarea lenta, cara y propensa a errores. Los modelos multimodales actuales prometen automatizarla sin entrenar un modelo para cada tipo de documento. Este proyecto quiere comprobar hasta dónde llega esa promesa: medir la precisión de un modelo de propósito general al clasificar y extraer datos de documentos con ruido realista, y demostrar en una herramienta interactiva, con una persona que valida los resultados, cuánto trabajo puede ahorrar.

## Alcance

### Dentro del proyecto

- Ingesta de las imágenes JPEG del dataset.
- Clasificación documental y extracción de entidades a JSON estructurado mediante un modelo multimodal servido por la API de Groq.
- Interfaz en Streamlit: carga e inspección de la imagen, ejecución del procesamiento y visualización de los resultados.
- Preguntas en lenguaje natural sobre el documento cargado (Visual QA).
- Edición y validación humana de las entidades extraídas.
- Exportación de los resultados a Excel, CSV y JSON.
- Control de errores: respuestas JSON malformadas, campos ausentes y fallos de conexión.
- Evaluación de la precisión en clasificación y extracción, y de los tiempos de respuesta de la API.

### Fuera del proyecto

- Entrenar o ajustar (fine-tuning) modelos propios.
- De momento, las ampliaciones de la planificación. Se abordarán, todas o en parte, solo si el alcance anterior se termina a tiempo:
  - Detección de anomalías y reglas de negocio sobre los datos extraídos.
  - Indicador de evidencia: el fragmento de texto literal en el que se basa cada dato.
  - Inferencia local con vLLM y un modelo abierto, en lugar de la API online.
  - Resaltado en la imagen (bounding boxes) de dónde está cada dato.

## Equipo

| Nombre | Rol | Contacto |
|---|---|---|
| Héctor Barro | Estudiante | hector.barro@rai.usc.es |
| Alejandro Barros | Estudiante | alejandro.barros0@rai.usc.es |
| Rodrigo Boquete | Estudiante | rodrigo.boquete@rai.usc.es |

**Tutor profesional (SDG Group):** Adriano Pezzi Fernández · adrianoluis.pezzi@sdggroup.com
**Tutor académico (USC):** Ismael Rodríguez Fernández · ismael.rodriguez@usc.es

## Datos

1000 imágenes JPEG de documentos médicos en inglés, con ruido añadido (marcas de agua, brillos, sombras), cada una con su JSON de referencia:

| Tipo | Imágenes | Carpeta | Verdad de referencia |
|---|---|---|---|
| Factura médica (`bill`) | 500 | `data/raw/Data/bills/` | `data/raw/Data/medical_bills_ground_truth.csv` |
| Informe de alta (`discharge_summary`) | 500 | `data/raw/Data/discharge_summaries/` | `data/raw/Data/discharge_summaries_ground_truth.csv` |

El dataset fue sacado de Kaggle : https://www.kaggle.com/datasets/devp1866/noisy-medical-document-images-ocr?resource=download 

## Tecnologías

- Python
- Streamlit para la interfaz
- API de Groq para el modelo multimodal. Candidato: `qwen/qwen3.8-27b`, que acepta imágenes y salida JSON con esquema. [PENDIENTE: comprobar que funciona con nuestros documentos. Es un modelo en *preview* en Groq y puede retirarse sin aviso.]
- Ruff como linter y formateador

## Estructura del repositorio

````
PIIA-2-cu-11/
├── .claude/
│   ├── agents/
│   └── skills/
├── .github/
├── .vscode/
├── data/
│   ├── processed/
│   └── raw/
├── decisions/
├── docs/
├── output/
├── script/
├── specs/
├── src/
├── tests/
├── .gitignore
├── AGENTS.md
├── ARCHITECTURE.md
└── README.md
```

## Instalación y uso

Requiere Python 3.11 o superior.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate · Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
```

`-e` instala en modo editable el paquete `procesamiento_documental` de `src/`, así que la app, los scripts y los notebooks lo importan sin más. El extra `dev` añade Ruff y pytest.

Copia `.env.example` como `.env` y rellena `GROQ_API_KEY` y `GROQ_MODEL`. `.env` no se sube a git.

### API de Groq y envío de imágenes

El cliente lee `GROQ_API_KEY` y `GROQ_MODEL` del entorno. Las imágenes de prueba se leen desde `data/raw/`, se codifican en Base64 y se incluyen en el mensaje como una URL `data:image/jpeg;base64,...`, junto con el texto del prompt. Por tanto, la imagen se transmite a la API online de Groq; no se envía únicamente una ruta local. No incluyas en el dataset documentos que no estés autorizado a compartir con ese servicio.

El flujo de clasificación y extracción realiza **dos llamadas consecutivas** con la misma imagen:

1. **Clasificación:** pide una respuesta JSON con `document_type`, cuyo valor debe ser `bill` o `discharge_summary`.
2. **Extracción:** según el tipo devuelto, carga `src/Hospital_Bill.json` o `src/Discharge_Summary.json` y solicita las entidades con ese esquema. Las claves requeridas deben conservarse; los datos no visibles o ilegibles deben representarse como `null`.

Si la clasificación falla o no devuelve un tipo válido, el script detiene el proceso y no realiza la extracción. La salida estructurada se solicita con `response_format` de tipo `json_schema` en modo estricto. La validación local de la clasificación comprueba que el JSON tenga un `document_type` permitido.

### Scripts y pruebas disponibles

- **`src/procesamiento_documental/prompts.py`**: módulo reutilizable, no un programa independiente. Define los prompts, los tipos documentales y el esquema de clasificación; también construye los mensajes multimodales (texto e imagen) y el `response_format` JSON Schema para las peticiones de clasificación y extracción.
- **`src/procesamiento_documental/ingesta.py`**: módulo reutilizable de ingesta. `load_dataset()` lee los dos CSV de verdad de referencia de `data/raw/Data/` y devuelve cada imagen con su tipo real y su JSON de referencia; falla si falta una imagen o una fila es incoherente. `sample_documents()` elige una muestra equilibrada por tipo con semilla fija, e `image_to_data_url()` codifica un JPEG como data URL en Base64 para enviarlo a Groq.
- **`src/procesamiento_documental/cliente.py`**: módulo reutilizable y única pieza que habla con Groq. `ModelClient.from_env()` lee `GROQ_API_KEY` y `GROQ_MODEL` (no carga `.env`: lo hace quien lo llama); `classify()` devuelve el tipo documental validado y `extract()` el JSON en bruto de la extracción, con el esquema del tipo. Cada respuesta incluye la latencia, los tokens de entrada y salida y el número de intentos. Ante un 429, un fallo de conexión o un error 5xx espera (lo que indique la cabecera `retry-after` o 2, 4, 8… segundos) y reintenta hasta 5 veces; si Groq pide esperar más de 60 s, falla sin esperar. La latencia mide solo el intento que tuvo éxito. Cualquier fallo de la llamada o una clasificación inválida lanza `ModelError`.
- **`tests/envio_imagenes_groq.py`**: prueba de extremo a extremo de los prompts del repositorio. Busca el primer JPEG de `data/raw/` en orden alfabético, lo envía primero para clasificar y, si la clasificación es válida, lo vuelve a enviar para extraer datos con el esquema correspondiente. Imprime ambas respuestas en la consola; no guarda resultados en `output/`. Ejecución:

```bash
.\.venv\Scripts\python.exe tests\envio_imagenes_groq.py
```

- **`tests/test_prompts.py`**: pruebas unitarias locales de la construcción de las peticiones. Comprueba que la clasificación incluye la imagen y su esquema, que la extracción usa el nombre y el esquema adecuados, y que se rechazan tipos documentales desconocidos. No llama a Groq ni comprueba la respuesta real del modelo. Ejecución:

```bash
.\.venv\Scripts\python.exe -m pytest tests\test_prompts.py
```

- **`tests/test_ingesta.py`**: pruebas unitarias de la ingesta sobre un dataset mínimo que crean en un directorio temporal, sin leer `data/raw/`. Comprueban el enlace entre filas e imágenes, el rechazo de filas incoherentes, la muestra reproducible y la codificación de la imagen. Ejecución:

```bash
.\.venv\Scripts\python.exe -m pytest tests\test_ingesta.py
```

- **`tests/test_cliente.py`**: pruebas unitarias del cliente con respuestas simuladas de Groq, sin llamar a la API ni gastar cuota. Comprueban la clasificación y la extracción, los reintentos ante 429, fallos de conexión y errores 5xx, que un error 400 no se reintenta y que se rechazan clasificaciones inválidas. Ejecución:

```bash
.\.venv\Scripts\python.exe -m pytest tests\test_cliente.py
```

Antes de subir cambios:

```bash
ruff check .
ruff format --check .
```

### Interfaz Streamlit

La interfaz permite elegir primero la categoría (`bills` o
`discharge_summaries`) y después una imagen de esa carpeta, o subir documentos
propios. También permite inspeccionar la imagen, editar la tabla de entidades y
descargar los resultados en JSON o CSV. Incluye el espacio de consulta en
lenguaje natural. La clasificación, extracción, anotación de bounding boxes y
respuestas del LLM se mostrarán cuando se conecten sus servicios al backend; la
interfaz no genera resultados de ejemplo.

La pestaña **Reporte de métricas** resume los 1000 documentos del dataset, indica
cuántos se han procesado en la sesión y muestra clasificación, confianza y
tiempos por documento. Cuando haya resultados, compara la clasificación con la
categoría de la carpeta y los campos extraídos con los CSV de referencia
(coincidencia exacta, ignorando mayúsculas y diferencias de espacios). Los
resultados se mantienen en la sesión actual de Streamlit y no se procesan
documentos en lote automáticamente.

#### Integración frontend-backend

Para conectar la interfaz hacen falta **2 puntos de integración**. Son funciones
de Python en `src/procesamiento_documental/integraciones.py`; no hace falta crear
dos servidores o dos APIs independientes. El backend puede implementar ambas
funciones usando los módulos del proyecto, Groq u otros servicios:

| Punto de integración | Entrada del frontend | Respuesta que espera la interfaz | Uso |
|---|---|---|---|
| `procesar_documento(imagen)` | Bytes de una imagen | `ResultadoProcesamiento` | Clasificación, entidades extraídas, confianza, duración y, opcionalmente, imagen anotada. |
| `responder_pregunta(imagen, pregunta, resultado)` | Bytes de la imagen, texto de la pregunta y resultado del procesamiento (o `None`) | Texto de respuesta | Consulta en lenguaje natural sobre el documento. |

El contrato de `ResultadoProcesamiento` incluye `document_type` (`bill` o
`discharge_summary`), `classification_confidence` (0–1 o `None`),
`processing_seconds` (o `None`), `entities` (objeto con el esquema documental
correspondiente) y `annotated_image` (bytes de imagen anotada o `None`). Para
mostrar bounding boxes, el backend puede devolver la imagen ya anotada en ese
campo; la interfaz todavía no consume coordenadas de cajas como estructura
separada.

Las métricas agregadas del reporte **no requieren un tercer servicio**: la app
las calcula con los resultados de procesamiento de la sesión y compara contra
las etiquetas de las carpetas y los CSV locales de referencia. La navegación
por las imágenes, la carga de ficheros, la edición y la exportación también son
funcionalidades del frontend. Actualmente los resultados solo se conservan en
la sesión activa de Streamlit; si se necesita historial entre sesiones o
usuarios, habría que añadir persistencia (por ejemplo, una base de datos), que
no forma parte de estos dos puntos mínimos.

Ambas funciones lanzan `IntegracionPendienteError` mientras no esté conectado
el backend, para que la interfaz indique explícitamente qué integración falta.

Lanza la aplicación desde la raíz del repositorio:

```bash
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```
