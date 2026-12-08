# Sistema de procesamiento documental mediante IA

> Proyecto Integrador de IA II · Grado en Inteligencia Artificial · USC · Curso 2026/27
> Caso de uso CU-11, propuesto por SDG Group

> **Estado (08-12-2026):** además del flujo de evaluación médica, la app permite subir imágenes o PDF, proponer perfiles desde OCR, editarlos y guardarlos localmente, extraer datos con ese perfil, revisarlos, consultarlos y exportarlos. Están hechos la ingesta del dataset, los prompts, el cliente de Groq, la validación y la tubería de un documento, con sus pruebas. La app muestra el tipo, la validación y las entidades en tablas editables, deja marcar el resultado como validado por una persona y responde preguntas sobre el documento con el último JSON validado, avisando de los datos que una persona ha corregido, y exporta el resultado corregido a JSON, CSV y Excel. El modelo es `qwen/qwen3.8-27b`, el único de Groq que acepta imágenes y salida en modo JSON. La evaluación ampliada (03-12-2026 a 08-12-2026), con la versión 1.3 de los prompts (`PROMPT_VERSION`) y 300 documentos repartidos en 15 lotes, cumple los cuatro objetivos de calidad de [`specs/evaluacion-metricas.md`](specs/evaluacion-metricas.md): clasificación, JSON válidos, latencia y coste. Las cifras están en «Tecnologías», y la app las muestra en la pestaña «Reporte de métricas».

## Qué es

Una herramienta web en Streamlit para extraer y consultar información de distintos documentos mediante perfiles editables. El dataset médico se conserva como ejemplo y mantiene su flujo específico:

- **Clasificación documental:** identificar si el documento es una factura médica o un informe de alta hospitalaria.
- **Detección de entidades:** extraer sus datos (hospital, paciente, diagnóstico, procedimientos, medicación, importes…) a un JSON estructurado.

Al subir un documento propio, el OCR local detecta texto y coordenadas; el modelo propone campos que la persona puede modificar antes de guardar el perfil. La extracción, la revisión, el chat y las evidencias usan ese perfil. También se pueden seleccionar y editar perfiles existentes.

## Motivación

Hoy en día, las organizaciones dedican mucho trabajo manual a leer, clasificar y transcribir los datos de sus documentos. Es una tarea lenta, cara y propensa a errores. Los modelos multimodales actuales prometen automatizarla sin la necesidad de entrenar un modelo para cada tipo de documento. Este proyecto quiere comprobar hasta dónde llega esa promesa: medir la precisión de un modelo de propósito general al clasificar y extraer datos de documentos con ruido realista, y demostrar en una herramienta interactiva, con una persona que valida los resultados, cuánto trabajo puede ahorrar.

## Alcance

### Dentro del proyecto

- Ingesta de las imágenes JPEG del dataset y carga de imágenes JPEG/PNG y PDF.
- Clasificación documental y extracción de entidades a JSON estructurado mediante un modelo multimodal servido por la API de Groq.
- OCR local de documentos cargados, con coordenadas por bloque y página.
- Perfiles documentales reutilizables, editables y guardados explícitamente en `data/profiles/`.
- Interfaz en Streamlit: carga e inspección de la imagen, ejecución del procesamiento y visualización de los resultados.
- Preguntas en lenguaje natural sobre el documento cargado, respondidas con los valores del JSON extraído y validado, sin volver a enviar la imagen ([ADR](decisions/consulta-por-rutas-json.md)).
- Localización OCR en la imagen de los campos que respaldan una respuesta del chat.
- Edición y validación humana de las entidades extraídas.
- Exportación de los resultados a Excel, CSV y JSON.
- Control de errores: respuestas JSON malformadas, campos ausentes y fallos de conexión.
- Evaluación de la precisión en clasificación y extracción, y de los tiempos de respuesta de la API.

### Fuera del proyecto

- Entrenar o ajustar (*fine-tuning*) modelos propios.
- Tres de las cuatro ampliaciones de la planificación. Quedan fuera de este proyecto sin condiciones; ninguna se abordará aunque sobre tiempo:
  - Detección de anomalías y reglas de negocio sobre los datos extraídos.
  - Indicador de evidencia: el fragmento de texto literal en el que se basa cada dato.
  - Inferencia local con vLLM y un modelo abierto, en lugar de la API online.

  La cuarta, el resaltado en la imagen de dónde está cada dato, sí entra, pero de otra forma: las regiones las localiza un OCR que se ejecuta en el equipo, no unas coordenadas pedidas al modelo (ver «Localización OCR» en «Dentro del proyecto»).

## Equipo

| Nombre | Rol | Contacto |
|---|---|---|
| Héctor Barro | Estudiante | hector.barro@rai.usc.es |
| Alejandro Barros | Estudiante | alejandro.barros0@rai.usc.es |
| Rodrigo Boquete | Estudiante | rodrigo.boquete@rai.usc.es |

**Tutores profesionales (SDG Group):** Adriano Pezzi Fernández · adrianoluis.pezzi@sdggroup.com 
Esteban Fabello Gonzalez · esteban.fabello@sdggroup.com
Pablo Hervada Presedo · pablo.hervada@sdggroup.com
**Tutor académico (USC):** Ismael Rodríguez Fernández · ismael.rodriguez@usc.es

## Datos

1000 imágenes JPEG de documentos médicos en inglés, con ruido añadido (marcas de agua, brillos, sombras), cada una con su JSON de referencia:

| Tipo | Imágenes | Carpeta | Verdad de referencia original | Verdad de referencia limpia |
|---|---|---|---|---|
| Factura médica (`bill`) | 500 | `data/raw/bills/` | `data/raw/medical_bills_ground_truth.csv` | `data/processed/medical_bills_cleaned.csv` |
| Informe de alta (`discharge_summary`) | 500 | `data/raw/discharge_summaries/` | `data/raw/discharge_summaries_ground_truth.csv` | `data/processed/discharge_summaries_cleaned.csv` |

Origen: [Noisy Medical Document Images (Kaggle)](https://www.kaggle.com/datasets/devp1866/noisy-medical-document-images-ocr).

La verdad de referencia original incluye campos que no aparecen en las imágenes de su tipo. `Notebooks/limpieza_datos.ipynb` los quita y guarda el resultado en `data/processed/`, que es lo que lee `load_dataset()`. Los esquemas de extracción tienen los mismos campos que la verdad limpia:

| Tipo | Campos que se quitan |
|---|---|
| Factura médica | `medications` |
| Informe de alta | `hospital.address`, `hospital.npi`, `cpt` y `price` de cada procedimiento, `insurance`, `financials` |

## Tecnologías

- Python 3.11 o superior.
- Streamlit para la interfaz ([ADR](decisions/interfaz-streamlit.md)).
- RapidOCR para OCR local y `pypdfium2` para renderizar PDF página a página.
- API de Groq para el modelo multimodal ([ADR](decisions/modelo-via-api-groq.md)). Modelo: `qwen/qwen3.8-27b`, el único de Groq que acepta imágenes y salida en modo JSON, así que no hay otro entre el que elegir. Es un modelo en *preview* y puede retirarse sin aviso; por eso se lee de `GROQ_MODEL`.

  **Resultado de la evaluación ampliada (08-12-2026).** Es la medición que vale. Los tres integrantes evaluaron 15 lotes disjuntos de 20 documentos entre el 03-12-2026 y el 08-12-2026: 300 documentos (150 facturas y 150 informes de alta), con `qwen/qwen3.8-27b`, `PROMPT_VERSION` 1.3 y `temperature=0` (ver [Evaluación ampliada](#evaluación-ampliada-entre-los-tres-integrantes)). Las cifras son las que imprime `script/agregar_evaluacion.py` sobre `resultados/evaluacion_agregada.csv`, y las que muestra la app. El modelo **cumple los cuatro objetivos de calidad**:

  | Objetivo | Umbral | Medido |
  |---|---|---|
  | Acierto en clasificación | ≥ 95 % | 300 / 300 (100 %) |
  | JSON válidos | ≥ 90 % | 300 / 300 (100 %) |
  | Latencia p95 por imagen | ≤ 10 s | 6,35 s (media 3,40 s) |
  | Coste de las 1000 imágenes | ≤ 10 USD | 4,82 USD (1,44 USD la muestra: 1 302 834 tokens de entrada y 100 567 de salida) |

  Ningún documento acabó con fallo de API: los dos que la cuota cortó en los lotes 5 y 6 se repitieron el 08-12-2026. Frente a la verdad de referencia son correctos 3243 de 3300 campos (98,3 %): 9 ausentes y 48 incorrectos. 247 de los 300 documentos tienen todos sus campos bien (82,3 %). Los errores se concentran en los informes de alta: 1302 / 1350 campos correctos y 105 / 150 documentos completos, frente a 1941 / 1950 campos y 142 / 150 documentos en las facturas. Por eso la revisión humana de la app sigue siendo necesaria, sobre todo en los informes de alta.

  El tiempo medio por documento del agregado (45,1 s) no es la latencia del modelo: incluye las esperas de los reintentos por el límite de uso de Groq.

  **Mediciones anteriores.** Cuatro ejecuciones de `script/evaluar_metricas.py` con 24 a 40 documentos, todas con `temperature=0`, que se conservan como historia de cómo se llegó a la versión 1.2. No entran en el agregado: son de versiones anteriores de los prompts. Objetivos de calidad de [`specs/evaluacion-metricas.md`](specs/evaluacion-metricas.md): clasificación ≥ 95 %, JSON válidos ≥ 90 %, latencia p95 ≤ 10 s y coste ≤ 10 USD las 1000 imágenes.

  | Fecha | `PROMPT_VERSION` | Muestra | Llegaron al modelo | Clasificación | JSON válidos | Latencia por imagen | Qué la cortó o la invalida |
  |---|---|---|---|---|---|---|---|
  | 11-11-2026 | 1.0 | 40 (20 + 20) | 26 | 25 / 26 (96 %) | 14 / 26 (54 %) | media 3,48 s, p95 6,89 s | Se agotó el límite diario de tokens de Groq (200 000 en el nivel `on_demand`). Además, Groq rechazó 12 extracciones con un 400 `json_validate_failed`. Esquemas anteriores a su revisión. |
  | 19-11-2026, 12:24 | anterior a 1.2: pedía `json_schema` estricto (el CSV no registra la versión exacta) | 24 (12 + 12) | 24 | 22 / 24 (92 %) | 11 / 24 (46 %): 5 facturas y 6 informes de alta | media 2,38 s, p95 3,25 s (11 imágenes) | Groq rechazó con un 400 `json_validate_failed` 11 extracciones y 2 clasificaciones. Esto llevó a la versión 1.2. |
  | 19-11-2026, 18:25 | **1.2** | 24 (12 + 12) | **8, todas facturas** | 8 / 8 | 7 / 8 | media 2,92 s (7 imágenes) | La cuota (429) cortó la prueba: 16 documentos, entre ellos los 12 informes de alta, no llegaron al modelo, y la extracción de la octava factura tampoco. |
  | **26-11-2026, 19:01** | **1.2** | 24 (12 + 12) | 23 | **23 / 24 (95,8 %)** | **23 / 24 (95,8 %)** | media 2,39 s, p95 2,78 s (23 imágenes) | Nada la invalida. Un informe de alta no llegó al modelo: la clasificación recibió un 429 por el límite diario de tokens, ya casi gastado antes de la ejecución. Cuenta como fallo en la clasificación y en los JSON válidos. |

  **Resultado de la medición del 26-11-2026.** Con `qwen/qwen3.8-27b` y `PROMPT_VERSION` 1.2, el modelo ya cumplía los cuatro objetivos de calidad, aunque con solo 24 documentos:

  | Objetivo | Umbral | Medido |
  |---|---|---|
  | Acierto en clasificación | ≥ 95 % | 23 / 24 (95,8 %); los 23 documentos clasificados, todos bien |
  | JSON válidos | ≥ 90 % | 23 / 24 (95,8 %); ninguno inválido por formato |
  | Latencia p95 por imagen | ≤ 10 s | 2,78 s (media 2,39 s) |
  | Coste de las 1000 imágenes | ≤ 10 USD | 4,66 USD (0,112 USD la muestra) |

  Frente a la verdad de referencia, de los 23 documentos extraídos son correctos 252 de 255 campos (98,8 %), sin ningún campo ausente, y 20 documentos tienen todos sus campos bien. Los 3 campos incorrectos están en 2 facturas y 1 informe de alta, uno en cada documento. Por eso la revisión humana de la app sigue siendo necesaria: un documento de cada ocho trae algún dato mal.

  El tiempo medio por documento del CSV de métricas (43,3 s) no es la latencia del modelo: incluye las esperas de los reintentos por el límite de uso de Groq. La latencia de las llamadas es la de la tabla.

  La ejecución se hizo sin precios, así que el script dio «sin comprobar: falta el coste». El coste se calculó después, con la misma fórmula que el script, a partir de los tokens que guardó `prueba_modelo_20261126-1901.csv` (99 714 de entrada y 7 996 de salida) y los precios de Groq para este modelo: 0,80 USD por millón de tokens de entrada y 4,00 USD por millón de salida. Es una cota inferior, porque la llamada rechazada con el 429 no informa de sus tokens.

  Los CSV de cada ejecución se guardan en `output/`, que no se versiona. Las cifras de esta tabla están copiadas de ellos.
- Ruff como linter y formateador, y pytest para las pruebas.

## Arquitectura y decisiones

La arquitectura de la solución está en **[`ARCHITECTURE.md`](ARCHITECTURE.md)**: dos diagramas (vista general y componentes de `src/`), la responsabilidad de cada componente y el flujo de extremo a extremo de cada funcionalidad.

Las decisiones de implementación están documentadas como ADRs en [`decisions/`](decisions/):

| ADR | Decisión |
|---|---|
| [`modelo-via-api-groq.md`](decisions/modelo-via-api-groq.md) | Inferencia con la API de Groq, con el modelo leído de `GROQ_MODEL` y el esquema validado en el cliente |
| [`esquemas-extraccion-documental.md`](decisions/esquemas-extraccion-documental.md) | Un JSON Schema por tipo documental, solo con los campos visibles, y una verdad de referencia limpia para evaluar |
| [`interfaz-streamlit.md`](decisions/interfaz-streamlit.md) | Interfaz en Streamlit como capa fina sobre `src/` |
| [`validacion-esquema-en-cliente.md`](decisions/validacion-esquema-en-cliente.md) | Groq solo devuelve JSON; el esquema se valida en el cliente, que pide al modelo corregir la respuesta |
| [`consulta-por-rutas-json.md`](decisions/consulta-por-rutas-json.md) | En la consulta, Groq solo elige rutas del JSON; el código lee los valores y redacta la respuesta |

El repositorio del código tiene además dos ADRs sobre herramientas de desarrollo, no sobre la solución: Ruff como linter y formateador (`decisions/linter-ruff.md`) y dónde vive la configuración de los asistentes de IA (`decisions/configuracion-asistentes.md`).

## Estructura del repositorio

````
PIIA-2-cu-11/
├── .claude/       # Configuración de asistentes de IA para el proyecto
│   ├── agents/    # Definiciones de agentes especializados
│   └── skills/    # Instrucciones y habilidades reutilizables para los agentes
├── .github/       # Instrucciones de GitHub Copilot, que remiten a AGENTS.md
├── .vscode/       # Configuración recomendada para trabajar en VS Code
├── data/          # Datos del proyecto
│   ├── processed/ # Datos derivados o transformados durante el procesamiento
│   └── raw/       # Dataset original y datos de referencia
├── decisions/     # Decisiones de arquitectura y diseño (ADR)
├── docs/          # Documentación general, materiales y actas del proyecto
├── Notebooks/     # Cuadernos para exploración y experimentación con los datos
├── output/        # Resultados generados, métricas y exportaciones (no se versiona)
├── resultados/    # Lotes de la evaluación ampliada y su agregado (se versiona)
├── script/        # Scripts auxiliares, incluida la evaluación del modelo
├── specs/         # Especificaciones funcionales, hechas y pendientes
├── src/           # Código fuente de la aplicación y del procesamiento documental
├── tests/         # Pruebas automatizadas del proyecto
├── .gitignore
├── AGENTS.md
├── ARCHITECTURE.md  # Arquitectura de la solución
└── README.md
````

### Especificaciones

En orden de ejecución; cada una depende de las anteriores.

| Spec | Encargo | Semana | Estado |
|---|---|---|---|
| [`validacion-extraccion.md`](specs/validacion-extraccion.md) | Validar el JSON de extracción contra su esquema y listar los campos ausentes | 2 | Hecha |
| [`prototipo-streamlit.md`](specs/prototipo-streamlit.md) | Primera versión de la app: cargar, procesar y ver resultados | 3 | Hecha |
| [`edicion-exportacion.md`](specs/edicion-exportacion.md) | Editar y validar los resultados, y exportarlos a JSON, CSV y Excel | 4 | Hecha |
| [`evaluacion-metricas.md`](specs/evaluacion-metricas.md) | Repetir la prueba del modelo con los esquemas revisados y comprobar si cumple los objetivos de calidad, reducir la prueba y la evaluación a 24 documentos por la cuota y mostrar el último reporte en la app | 2 → 5 | Hecha |
| [`consulta-documento.md`](specs/consulta-documento.md) | Responder las preguntas con el último JSON validado y avisar de los datos corregidos por una persona | 4 | Hecha |
| [`evaluacion-ampliada.md`](specs/evaluacion-ampliada.md) | Repartir la evaluación en lotes de 20 documentos entre los tres integrantes, subir cada lote al repositorio, juntarlos y mostrar el agregado en la app | 6 | Hecha |

La consulta al documento y los campos adicionales se hicieron en la semana 4 sin spec. Su comportamiento base está descrito en [`ARCHITECTURE.md`](ARCHITECTURE.md) (componente Integraciones y flujo 3, «Preguntar sobre el documento») y en el [ADR de consulta por rutas JSON](decisions/consulta-por-rutas-json.md); `consulta-documento.md` solo cubre lo que se añade sobre ellos.

## Instalación y uso

Hay dos formas de ejecutar la app: **con Docker** (no instalas Python ni dependencias; ver [Ejecutar con Docker](#ejecutar-con-docker)) o **en local** con un entorno virtual, como se explica a continuación.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate · Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
```

`-e` instala en modo editable el paquete `procesamiento_documental` de `src/`, así que la app, los scripts y las pruebas lo importan sin más. Es obligatorio: los esquemas JSON están en `src/`, fuera del paquete, y solo se encuentran con la instalación editable. El extra `dev` añade Ruff y pytest.

Crea en la raíz un fichero `.env` (no se sube a git) con tu clave de Groq y el modelo:

```
GROQ_API_KEY=tu_clave
GROQ_MODEL=qwen/qwen3.8-27b
```

> **Privacidad:** en el flujo médico del dataset, la imagen se envía a Groq. En el flujo genérico, el OCR y el renderizado PDF son locales, pero el texto reconocido, las coordenadas, el perfil y los datos extraídos se envían a Groq para proponer campos y extraer. Las consultas envían el JSON y la pregunta, no la imagen. No proceses documentos que no estés autorizado a compartir con ese servicio.

### Ejecutar con Docker

Es la forma más sencilla de arrancar la app: solo necesitas Docker. El OCR, los modelos y las dependencias van dentro de la imagen.

**Requisitos**

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows y macOS) o Docker Engine con el plugin Compose (Linux), **abierto y en marcha**.
- Comprueba que funciona con `docker compose version` y `docker info`. Si `docker info` da un error de conexión, Docker no está arrancado.

**1. Preparar el proyecto (solo una vez)**

```bash
git clone https://github.com/HectorBarro/PIIA-2-cu-11.git
cd PIIA-2-cu-11
```

Crea en la raíz un fichero `.env` con tu clave de Groq y el modelo (el mismo que en la instalación local; no se sube a git):

```
GROQ_API_KEY=tu_clave
GROQ_MODEL=qwen/qwen3.8-27b
```

El dataset ya viene en el repositorio (`data/raw/` y `data/processed/`). Sin `.env` la app arranca, pero el botón «Procesar documento» queda desactivado y el panel lateral dice «Modelo: sin configurar».

**2. Primera vez: construir y arrancar**

```bash
docker compose up --build -d
```

- `--build` construye la imagen. La primera vez tarda unos minutos y descarga alrededor de 1,7 GB.
- `-d` deja el contenedor en segundo plano y te devuelve la terminal. Sin `-d`, los registros salen en la terminal y se para con `Ctrl+C`.
- Cuando termine, abre <http://localhost:8501>. Tarda unos segundos en responder; `docker compose ps` muestra `healthy` cuando está lista.

**3. Uso diario (el contenedor ya está creado)**

`up --build` es para la primera vez y para actualizar. Después **no hace falta repetirlo**:

| Quiero… | Comando |
|---|---|
| Parar la app | `docker compose stop` |
| Volver a arrancarla | `docker compose start` |
| Reiniciarla | `docker compose restart` |
| Ver si está en marcha | `docker compose ps` |
| Ver sus registros (salir con `Ctrl+C`) | `docker compose logs -f` |

También puedes pararla y arrancarla con los botones de Docker Desktop. Si el contenedor no existe (por ejemplo, tras un `down`), `start` no hace nada: usa `docker compose up -d`, que no reconstruye la imagen si ya existe.

El contenedor no se arranca solo: al cerrar Docker Desktop o reiniciar el equipo se para, y al volver a abrir Docker sigue parado hasta que lo arranques con `docker compose start` (o `docker compose up -d`).

**4. Cuándo hay que volver a construir**

| Qué ha cambiado | Qué hacer |
|---|---|
| El código (`src/`), por ejemplo tras un `git pull` | `docker compose up --build -d` |
| Las dependencias (`pyproject.toml`) | `docker compose up --build -d` |
| El `.env` (clave o modelo) | `docker compose up -d` (recrea el contenedor con las variables nuevas) |
| Los datos de `data/` | Nada: es una carpeta compartida y se ve al momento |

El código va copiado dentro de la imagen: si lo cambias y no reconstruyes, el contenedor sigue con el código antiguo.

**5. Parar del todo y limpiar**

```bash
docker compose down              # borra el contenedor y su red; tus datos no se tocan
docker compose down --rmi all    # además borra la imagen (se reconstruirá la próxima vez)
```

**Qué se guarda dónde**

| Carpeta | Contenido | Al borrar el contenedor |
|---|---|---|
| `data/` | Dataset y perfiles guardados (`data/profiles/`) | Se conserva: es tu carpeta, compartida con el contenedor |
| `output/` | Reportes de métricas y exportaciones | Se conserva |
| `resultados/` | Lotes y agregado de la evaluación ampliada, de solo lectura para la app | Se conserva: es la carpeta del repositorio |
| Sesión de la app | Documentos subidos, revisiones y validaciones en curso | Se pierde al reiniciar o recargar: vive en la memoria de la sesión |

Exporta lo validado antes de parar la app si lo necesitas.

**Problemas frecuentes**

- **`error during connect`, `Cannot connect to the Docker daemon` o `dockerDesktopLinuxEngine`:** Docker no está arrancado. Abre Docker Desktop, espera a que diga que está en marcha y repite el comando.
- **`ports are not available … 8501`:** otro programa usa ese puerto, por ejemplo la app arrancada en local con `streamlit run`. Cierra esa app o usa otro puerto: `APP_PORT=8502 docker compose up -d` (en PowerShell: `$env:APP_PORT=8502; docker compose up -d`) y abre <http://localhost:8502>.
- **«Procesar documento» está desactivado o el panel dice «Modelo: sin configurar»:** falta el `.env` o está vacío. Créalo en la raíz del proyecto, junto a `docker-compose.yml`, y ejecuta `docker compose up -d`.
- **He cambiado el código y la app no lo refleja:** reconstruye con `docker compose up --build -d`.
- **No se ve el dataset:** arranca desde la raíz del repositorio, donde está `docker-compose.yml`, para que `./data` apunte a la carpeta correcta.

**Sin Docker Compose**

Con la imagen ya construida (`docker build -t procesamiento-documental .`), este comando crea el contenedor equivalente. Después se para y se arranca con `docker stop piia` y `docker start piia`:

```bash
docker run -d --name piia -p 8501:8501 --env-file .env -v "$(pwd)/data:/app/data" -v "$(pwd)/output:/app/output" -v "$(pwd)/resultados:/app/resultados:ro" procesamiento-documental
```

En PowerShell, sustituye `$(pwd)` por `${PWD}`.

### Cómo funciona el procesamiento

Hay dos flujos:

**Documentos del dataset médico**

Cada documento se procesa con **dos llamadas** consecutivas a Groq, con la misma imagen:

1. **Clasificación:** el modelo devuelve `{"document_type": ...}` con `bill` o `discharge_summary`. Si la respuesta no es válida, no se hace la extracción.
2. **Extracción:** con el esquema del tipo devuelto, el modelo devuelve las entidades en JSON. Cada tipo tiene su propio esquema, con campos distintos. Se mantienen todas las claves del esquema; los datos no visibles o ilegibles van como `null`.

**Documentos subidos con perfil**

1. La app valida el fichero y renderiza cada página del PDF como imagen.
2. RapidOCR reconoce localmente texto y coordenadas; cada bloque recibe un ID que incluye la página.
3. Por defecto el perfil se detecta solo (ver abajo); la persona también puede elegir uno o pedir una propuesta. Puede editar, añadir y quitar campos antes de guardarlo explícitamente.
4. El modelo extrae los datos según el esquema generado desde el perfil y devuelve referencias a los bloques OCR. Python valida tanto los datos como los IDs citados.
5. El chat selecciona rutas del JSON y Python redacta la respuesta; los IDs de evidencia permiten resaltar las cajas correspondientes en la página correcta.
6. La persona edita el JSON, lo valida y descarga JSON o CSV.

El OCR no asigna semántica por sí solo: la propuesta del modelo da nombres a los campos detectados y la persona confirma el perfil. Los perfiles iniciales `bill` y `discharge_summary` se generan desde los esquemas médicos existentes.

Las llamadas al modelo piden `response_format={"type": "json_object"}`: Groq solo garantiza que la salida sea un objeto JSON, no que cumpla el esquema. Antes se pedía `json_schema` en modo estricto, pero Groq no lo aplicaba en estas peticiones: el modelo generaba libremente y Groq rechazaba con un 400 `json_validate_failed` lo que no cumplía el esquema (en la ejecución del 19-11-2026, 11 de 22 extracciones y 2 de 24 clasificaciones, una de ellas con un `document_type` fuera del `enum`, algo imposible con el modo estricto aplicado).

Ahora el esquema se comprueba en `cliente.py`:

1. El prompt de sistema muestra la estructura que debe tener la respuesta, generada desde el esquema con `schema_skeleton()`.
2. `ModelClient.complete()` valida la respuesta con `jsonschema` contra el esquema de la llamada.
3. Si no lo cumple, o Groq la rechaza con un 400 `json_validate_failed` por no ser JSON, le devuelve al modelo su respuesta y la lista de errores, y le pide que la corrija. Hace como máximo 3 llamadas en total (`MAX_FORMAT_ATTEMPTS`).
4. Si la última respuesta sigue sin cumplir el esquema, se devuelve igualmente y la validación (`validate_extraction()`) la marca como inválida; si la última la rechazó Groq, la llamada falla con `ModelError`.

El JSON nunca se repara en el código: no se rellenan claves ni se borran las que sobran.

### Código

| Módulo | Qué hace |
|---|---|
| `src/procesamiento_documental/ingesta.py` | Lee el dataset médico y sus referencias limpias; valida JPEG/PNG/PDF y renderiza los PDF en páginas PNG. |
| `src/procesamiento_documental/localizacion.py` | Ejecuta RapidOCR localmente y asigna a cada bloque un ID, página, texto y caja. También localiza evidencias del chat y dibuja las cajas: `draw_evidence_boxes()` resalta en rojo las de una respuesta y `draw_numbered_boxes()` dibuja en azul todas las del OCR, cada una con su número. |
| `src/procesamiento_documental/perfiles.py` | Define perfiles documentales editables, valida sus rutas y genera JSON Schema anidados con listas repetibles. Los perfiles iniciales salen de los esquemas médicos; las personalizaciones se guardan explícitamente en `data/profiles/`. |
| `src/procesamiento_documental/prompts.py` | Prompts y esquemas para los dos flujos médicos, propuestas de perfiles, extracción OCR genérica y consultas. `PROMPT_VERSION` identifica los prompts usados por la evaluación. |
| `src/procesamiento_documental/cliente.py` | La única pieza que habla con Groq. `ModelClient.from_env()` lee `GROQ_API_KEY` y `GROQ_MODEL`; ofrece clasificación y extracción médica, propuesta de campos y extracción según perfil. Valida las respuestas y pide corregirlas si no cumplen su esquema. |
| `src/procesamiento_documental/validacion.py` | `validate_extraction()` comprueba el JSON de extracción contra el esquema de su tipo, formatos incluidos, y lista las rutas de los campos ausentes (`null` o lista vacía). Solo informa: no corrige el JSON, y una respuesta mala del modelo no lanza excepciones. |
| `src/procesamiento_documental/pipeline.py` | `process_document()` encadena la clasificación, la extracción y la validación de una imagen y devuelve un `DocumentResult`. Ningún fallo del modelo sale como excepción: queda anotado con su etapa (`classification` o `extraction`). `normalize_extraction()` guarda `financials.insurance_adjustment` en valor absoluto, como la referencia, aunque la factura lo imprima en negativo, y en los informes de alta deja un procedimiento por objeto: parte por comas lo que el modelo juntó y vuelve a unir los nombres de `PROCEDURES_WITH_COMMA` (los cuatro del dataset con coma en el nombre). Un procedimiento nuevo con coma que no esté en esa lista acabaría partido. |
| `src/procesamiento_documental/metricas.py` | `compare_extraction()` compara una extracción con su verdad de referencia y cuenta los campos evaluables, los correctos y los ausentes. |
| `src/procesamiento_documental/tablas.py` | `entities_to_tables()` reparte el JSON de extracción en las tablas del tipo de documento: `campos`, `procedimientos` y, en los informes de alta, `medicamentos`. `tables_to_entities()` es su inversa: reconstruye el JSON desde las tablas, ya editadas, con el tipo que el esquema da a cada campo. `validate_tables()` valida ese JSON con `validate_extraction()`. |
| `src/procesamiento_documental/tablas_perfil.py` | `profile_to_tables()` reparte el JSON de un perfil genérico en la tabla `campos` y una tabla `lista:<ruta>` por cada lista, con una columna por campo del perfil; `profile_tables_to_entities()` las devuelve a JSON, con el tipo de cada campo, y `validate_profile_tables()` las valida contra el esquema del perfil. |
| `src/procesamiento_documental/revision.py` | `entity_changes()` lista los campos en los que el JSON validado por una persona no vale lo mismo que el que extrajo el modelo, con los dos valores. Las listas se comparan enteras, y `null`, una lista vacía, un texto en blanco y una clave ausente cuentan como el mismo valor. |
| `src/procesamiento_documental/exportacion.py` | `to_json_bytes()`, `to_csv_bytes()` y `to_excel_bytes()` generan en memoria, sin escribir en disco, los ficheros de exportación del resultado de un documento. `export_file_name()` da su nombre: `<imagen>_entidades.<extensión>`. |
| `src/procesamiento_documental/mensajes.py` | `model_error_message()` traduce un fallo (etapa, tipo, código HTTP y código de error de Groq) a un `UserMessage` en castellano: qué ha pasado (`problem`) y qué hacer (`action`). Las etapas son la clasificación, la extracción, la consulta (`STAGE_QUESTION`) y el campo adicional (`STAGE_ADDITIONAL_FIELD`), y cada mensaje dice cómo repetir en la suya: «Procesar documento», volver a enviar la pregunta o «Extraer campo de la imagen». Cubre el 400 `json_validate_failed`, otros 400, 401, 403, 404, 413, 429, 5xx, los fallos de conexión y las respuestas inutilizables, y los motivos que se detectan sin Groq (`KIND_*`): imagen no válida, configuración ausente, documento sin procesar, pregunta vacía, nombre de campo vacío y campo no encontrado. Lo demás recibe un mensaje genérico. También tiene los avisos de un fallo del OCR. |
| `src/procesamiento_documental/demo_errores.py` | Modo demostración de fallos (ver «Demostración de fallos»). `SCENARIOS` es el catálogo de escenarios: nombre para la URL, etapa que falla y descripción. `demo_mode()` lee `DEMO_ERRORES` y el parámetro `fallo` de la URL; `SimulatedClient` sustituye a `ModelClient` sin red, devuelve la factura de ejemplo `EXAMPLE_BILL` y solo falla en la etapa del escenario. |
| `src/procesamiento_documental/integraciones.py` | Las funciones que usa la app: `procesar_documento()` traduce el resultado de la tubería, `responder_pregunta()` responde sobre el JSON del modelo o, si lo hay, sobre el validado, `responder_preguntas()` resuelve un lote de preguntas independientes en una sola llamada, `extraer_campo_adicional()` busca en la imagen un campo pedido bajo demanda y `extraer_campo_adicional_con_perfil()` lo busca en el texto OCR de un documento con perfil genérico. También propone y valida perfiles y extrae y valida datos con OCR para cualquier perfil. |

### Pruebas

Con el entorno virtual activado. Con el Python del sistema, sin `pip install -e ".[dev]"`, las pruebas fallan antes de empezar con `ModuleNotFoundError: No module named 'procesamiento_documental'`.

```bash
python -m pytest     # pruebas unitarias, sin red ni cuota de Groq
ruff check .         # obligatorio antes de subir cambios
ruff format --check .
```

Prueba de extremo a extremo con la API real: clasifica y extrae el primer JPEG de `data/raw/` e imprime las dos respuestas, sin guardar nada.

```bash
python tests/envio_imagenes_groq.py
```

### Prueba del modelo y evaluación de métricas

Una sola ejecución mide el modelo de `GROQ_MODEL` y compara su extracción con la verdad de referencia:

```bash
python script/evaluar_metricas.py
python script/evaluar_metricas.py --per-type 3
python script/evaluar_metricas.py --precio-entrada <USD/M> --precio-salida <USD/M>   # otro precio
```

Procesa 12 facturas y 12 informes de alta (muestra fija, semilla 42); `--per-type N` cambia el número de cada tipo. Llama a Groq una sola vez por documento. Con ese mismo resultado guarda dos ficheros en `output/`, con una fila por documento cada uno:

- `prueba_modelo_<AAAAMMDD-HHMM>.csv`: tipo predicho, validez del JSON, latencia de cada llamada, tokens, intentos (incluidas las llamadas que piden corregir el formato), campos ausentes y el texto en bruto de la extracción.
- `metricas_<AAAAMMDD-HHMMSS-ffffff>.csv`: clasificación, validez del JSON, conteos de campos frente a la referencia, errores y tiempo total. No guarda los valores de referencia ni los extraídos.

Al terminar imprime el resumen de las métricas y el de la prueba: acierto en clasificación, JSON válidos, latencia, errores por etapa, coste estimado y si se cumplen los objetivos de calidad. El coste se calcula siempre con el precio de Groq para el modelo, fijo en `metricas.py`: 0,80 USD por millón de tokens de entrada (`DEFAULT_INPUT_PRICE`) y 4,00 USD por millón de salida (`DEFAULT_OUTPUT_PRICE`), consultado el 03-12-2026. Si Groq lo cambia, se actualizan esas constantes, o se pasa otro precio con `--precio-entrada` o `--precio-salida`, cada uno por separado. Con los tokens de la ejecución del 26-11-2026, ese precio da unos 4,66 USD por las 1000 imágenes.

Gasta cuota de Groq y envía imágenes: son 48 llamadas con la muestra por defecto. En el nivel `on_demand` el límite es de 200 000 tokens al día; si se agota a mitad de la ejecución, los documentos restantes quedan como errores con un 429, y hay que descontarlos al leer el resumen.

La comparación es `compare_extraction()` de `metricas.py`: compara los campos no nulos de la verdad de referencia limpia, ignorando mayúsculas y espacios. Las listas se comparan completas y en orden, como un solo campo. Un documento es correcto si coinciden todos sus campos evaluables. Una extracción sin objeto JSON queda fuera del acierto de extracción, y un fallo sin clasificación, fuera del acierto de clasificación. El tiempo incluye los reintentos y las esperas.

### Evaluación ampliada entre los tres integrantes

La cuota diaria de Groq da para unos 24 documentos por clave, y en la práctica el último del lote se quedaba sin cuota. Para medir sobre más documentos, cada integrante evalúa cada día un lote distinto de 20 documentos (10 facturas y 10 informes de alta, `BATCH_PER_TYPE` en el script), con su propia clave, y los lotes se suben al repositorio. Ningún documento se repite entre lotes: cada tipo se baraja una vez con la semilla 42, y cada lote toma su propio tramo (`batch_documents()` de `ingesta.py`).

| Día | Integrante 1 | Integrante 2 | Integrante 3 |
|---|---|---|---|
| 1 | lote 1 | lote 2 | lote 3 |
| 2 | lote 4 | lote 5 | lote 6 |
| 3 | lote 7 | lote 8 | lote 9 |
| 4 | lote 10 | lote 11 | lote 12 |
| 5 | lote 13 | lote 14 | lote 15 |

El «día» es el día de la campaña, no del calendario: quien se salte uno hace el siguiente que le toque, y los lotes no se pisan. Cada día, desde la raíz del repositorio y con la cuota sin gastar (es decir, sin haber usado antes la app con esa clave):

```bash
git pull
python script/evaluar_metricas.py --integrante 2 --dia 1
git add resultados/evaluacion/lote_02.csv
git commit -m "Lote 2 de la evaluación ampliada"
git push
```

El script escribe los CSV locales de `output/`, como siempre, y además `resultados/evaluacion/lote_<NN>.csv`. Este fichero se versiona y tiene una fila por documento: lote, integrante, fecha, modelo, `PROMPT_VERSION`, las columnas del CSV de métricas, las latencias, los tokens y los intentos. No guarda valores extraídos ni de referencia. Como cada integrante escribe su propio fichero, los `push` no entran en conflicto.

Si la cuota corta un lote, se relanza el mismo comando otro día: el script reutiliza los documentos ya hechos y solo vuelve a procesar los que faltan o fallaron por la API. Si el lote se midió con otro modelo u otra `PROMPT_VERSION`, el script se niega a tocarlo. `--per-type N` (hasta 10) usa solo los N primeros documentos de cada tipo del lote, para hacer una prueba corta; ese lote de prueba hay que borrarlo antes de empezar.

Para juntar los lotes, después de `git pull`:

```bash
python script/agregar_evaluacion.py
```

Escribe `resultados/evaluacion_agregada.csv`, que es el que muestra la app, e imprime los dos resúmenes sobre todos los documentos, con el coste estimado (con el precio fijo de `metricas.py`, o el de `--precio-entrada` y `--precio-salida`) y el veredicto de los objetivos de calidad. No llama a Groq. Termina con un error si un documento aparece en dos lotes o si hay lotes medidos con modelos o `PROMPT_VERSION` distintos, porque no serían comparables. Conviene que lo ejecute una sola persona y suba el agregado.

### Interfaz Streamlit

`src/app.py` solo contiene presentación: la conversión entre el JSON y las tablas, la validación y las llamadas a Groq viven en `procesamiento_documental`.

- **Documentos:** se elige una imagen del dataset médico, por tipo, o se suben imágenes JPEG/PNG o un PDF propios. Los ficheros subidos no se guardan en disco. El PDF se renderiza y muestra página a página. Si el contenido de un fichero JPEG no es válido, la app lo dice y no deja procesarlo.
- **Detección automática del perfil:** el selector «Perfil documental» arranca en «Detectar automáticamente». Al pulsar «Procesar documento», tras el OCR, una llamada de solo texto a Groq recibe el nombre, la descripción y los campos de los perfiles guardados, y el comienzo del texto del documento (hasta 4000 caracteres), y elige el que encaja o ninguno. Si hay uno, extrae con él y lo indica con un mensaje con el icono de IA y el id del perfil sobre los datos extraídos (y bajo «Clasificación»); el selector sigue en automático para el documento siguiente, y para forzar otro perfil basta con elegirlo. Si ninguno encaja, pasa a «Proponer un perfil nuevo con OCR» y lo avisa. Un id que no esté en la lista cuenta como «ninguno». Elegir un perfil a mano no hace esa llamada.
- **Perfiles:** para una carga propia se puede seleccionar un perfil existente, editar sus campos y guardarlo, o pedir al OCR que proponga un perfil nuevo. La propuesta se puede corregir, ampliar o reducir antes de guardarla. Los perfiles se guardan localmente en `data/profiles/`.
- **Idiomas OCR:** esta configuración de RapidOCR se basa en el modelo incluido por defecto, orientado principalmente a chino e inglés. La extracción semántica es genérica, pero todavía no hay selector ni garantía de OCR para todos los alfabetos e idiomas; conviene comprobar la calidad con documentos reales antes de usar otros idiomas.
- **Campos adicionales:** bajo las tablas de «Documento» hay una tabla editable de campos adicionales (nombre y valor), en el flujo médico y en los perfiles genéricos. Se añaden filas a mano o con «Extraer campo de la imagen», en la pestaña de consulta: en un documento médico se busca en la imagen y en uno con perfil, en su texto OCR, también si es un PDF de varias páginas. «Marcar como validado» exige que la tabla sea correcta (sin valores sin nombre, nombres sin valor ni nombres repetidos) y guarda una copia: el chat responde con ella y avisa de lo que una persona corrigió como `additional_fields.<nombre>`. Pedir un campo que ya está en la tabla devuelve su valor sin volver a leer el documento, para no pisar lo editado. En la pestaña de consulta, a la derecha de la tabla de campos adicionales, el botón «Ubicación» abre un desplegable con las coordenadas OCR de cada valor (página, izquierda, arriba, derecha y abajo, en píxeles) y la imagen con sus cajas; un valor que no se localiza con fiabilidad aparece como «No localizado», sin inventar una posición, y «Ampliar» lo abre en una ventana grande. Las exportaciones incluyen los campos adicionales, validados (ver «Exportación»).
- **Perfiles genéricos:** los documentos subidos se extraen con el perfil seleccionado, se revisan en tablas editables y se validan contra el esquema generado desde ese perfil. La tabla `Campos` reúne los campos sueltos (con su ruta, como `account.number`) y cada lista del perfil (`transactions[]`, `tags[]`) tiene su propia tabla, con una columna por campo, en la que se pueden añadir y borrar filas. Una celda vacía es `null`, y un número o un booleano escritos como texto se guardan con su tipo; los textos y las fechas no se convierten, así que conservan los ceros a la izquierda. Una lista dentro de otra cabe en una celda, como JSON. El JSON resultante se exporta a JSON y CSV con rutas a los campos. El OCR conserva las cajas por página y las referencias citadas por la extracción; la consulta resalta las cajas en la página correspondiente y, si una evidencia no se puede localizar, lo indica en lugar de inventar una posición. Lo que sigue describe el flujo médico del dataset.
- **Texto y cajas del OCR:** bajo la imagen del documento, el interruptor «Ver texto y cajas del OCR» (activo cuando el documento está procesado) muestra la imagen con todas las cajas que reconoce el OCR, numeradas en azul, y una tabla con el número, la página, el texto, la confianza, las coordenadas de la caja en píxeles (izquierda, arriba, derecha y abajo) y el ID del bloque. Los números de la imagen son los de la tabla. «Ampliar» abre una ventana grande con las dos cosas. Si el OCR falló o no encontró texto, lo dice. No llama a Groq, y la imagen solo se dibuja mientras el interruptor está activado.
- **Tiempos del documento:** bajo «Métricas», en la barra lateral, «Latencia del modelo» es lo que tarda Groq en responder, sumando sus llamadas, y «Tiempo total», lo que pasa desde que se pulsa «Procesar documento» hasta tener el resultado: incluye el OCR local y las esperas por el límite de uso de Groq, que la latencia no cuenta. La pestaña «Reporte de métricas» muestra las dos columnas en la tabla de documentos de la sesión. El motor OCR se carga en segundo plano al arrancar la app y, en el flujo médico, el OCR corre a la vez que las llamadas a Groq, así que su tiempo apenas se suma al total.
- **Pestaña «Documento»:** muestra la imagen y, tras pulsar «Procesar documento», el tipo predicho, si el JSON cumple el esquema (con los errores si no), los campos ausentes, las tablas editables del tipo de documento, el JSON editado, la latencia y los tokens de cada llamada y el JSON en bruto que devolvió el modelo, que no cambia al editar. Las tablas son `campos`, `procedimientos` y, en los informes de alta, `medicamentos`. Si el procesado falla, la app no muestra el texto técnico de Groq: un aviso en castellano explica qué ha pasado, nombrando la etapa (identificar el tipo o extraer los datos), y qué hacer, por ejemplo reintentar, esperar a que se libere la cuota o revisar `GROQ_API_KEY` o `GROQ_MODEL`. El texto original queda plegado en «Detalle técnico del error». Una imagen no válida o un fallo inesperado se muestran igual, sin trazas de Python.
- **Edición y validación humana:** en `campos` se corrige la columna `valor`; la columna `campo` no se edita. En `procedimientos` y `medicamentos` se pueden además añadir y borrar filas. Tras cada cambio la app reconstruye el JSON con `tables_to_entities()` y lo valida contra el esquema de su tipo: los errores, con la ruta del campo, y los campos ausentes aparecen sobre las tablas. Una celda vacía es `null`, una tabla de lista sin filas es `null` y un número escrito como texto se guarda como número; los códigos (`cpt`, `npi`) son texto y conservan los ceros a la izquierda. El botón «Marcar como validado» solo está activo si el JSON editado es válido, y cualquier edición posterior lo deja otra vez como no validado. Editar no llama a Groq.
- **Exportación:** bajo las tablas, tres botones descargan el resultado como `<imagen>_entidades.json`, `.csv` y `.xlsx`, donde `<imagen>` es el nombre del documento sin la extensión. Solo están activos cuando una persona ha marcado el resultado como validado, y se exporta la última versión validada, con sus campos adicionales, no la respuesta original del modelo ni lo que haya editado después. Si hay cambios posteriores sin validar, un aviso lo dice y hay que volver a pulsar «Marcar como validado» para exportarlos. El JSON lleva `source_file`, `document_type`, `validated_by_human`, `entities` y `additional_fields`, que son los campos adicionales aparte de los del esquema. El CSV tiene las columnas `campo` y `valor`, con una fila por valor, y al final una por cada campo adicional con la ruta `additional_fields.<nombre>`; y rutas como `patient.name` o `procedures[0].cpt`; va en UTF-8 con BOM y un `null` es una celda vacía. El Excel tiene una hoja por tabla y, si hay campos adicionales, la hoja `campos_adicionales`. Los códigos conservan los ceros a la izquierda en los tres; al abrir el CSV en una hoja de cálculo hay que importar la columna `valor` como texto para no perderlos.
- **Pestaña «Consulta al documento»:** permite conversar sobre el JSON del documento y pedir campos adicionales visibles en la imagen. «Marcar como validado» funciona como un guardado para el chat: responde con el último JSON validado y, mientras no se haya validado ninguno, con el que extrajo el modelo. Editar después de validar no cambia lo que usa el chat hasta que se valida otra vez. Una línea sobre el chat dice qué versión está usando y si hay cambios sin validar. El chat localiza el dato en el JSON y responde con su valor; si la pregunta es ambigua o el dato falta, pide una aclaración. A una pregunta general, como «¿qué me puedes contar sobre este documento?», responde con un resumen breve: el tipo de documento, los campos con valor (las listas, por su número de elementos) y los que están vacíos. Cada respuesta con evidencias lleva a su derecha un botón «Referencias» que abre un desplegable con una tabla (origen, campo y valor) y la imagen del documento con las cajas OCR resaltadas, de modo que las referencias solo ocupan espacio cuando se piden. El botón «Ampliar» del desplegable abre una ventana grande con la misma tabla y la imagen a todo el ancho, para ver bien las cajas. Cuando una respuesta se apoya en un dato corregido, lo dice, y debajo aparece el campo y el valor que había extraído el modelo. Si la consulta o el campo adicional fallan, la app los muestra igual que un fallo del procesado: un aviso en castellano con qué ha pasado y qué hacer, y el texto original plegado en «Detalle técnico del error». Si el OCR falla, un aviso en la pestaña «Documento» explica que el chat no podrá señalar los datos en la imagen; el documento se puede revisar, exportar y consultar igualmente.
- **Pestaña «Reporte de métricas»:** resume los 1000 documentos del dataset, cuántos se han procesado en la sesión, el acierto de clasificación frente al tipo del dataset y los tiempos. Un documento cuya clasificación falló aparece como «Error» y no cuenta en el acierto. Al final, la sección «Evaluación agregada» muestra `resultados/evaluacion_agregada.csv` (ver [Evaluación ampliada](#evaluación-ampliada-entre-los-tres-integrantes)): cuántos documentos, lotes e integrantes reúne, el modelo y la `PROMPT_VERSION`, el acierto de clasificación, los campos correctos, los documentos completos, los JSON inválidos, los fallos de API y por tipo, el tiempo medio, la latencia p95 y la tabla por documento. No llama a Groq; si no hay agregado, indica los comandos para generarlo.

Si faltan `GROQ_API_KEY` o `GROQ_MODEL`, la app indica qué variable configurar y desactiva el procesamiento; se puede seguir navegando por los documentos. Los resultados, las correcciones y las conversaciones se conservan solo en la sesión activa de Streamlit: volver a un documento ya procesado muestra su resultado, con lo que se haya corregido y su marca de validación, sin llamar a Groq. Volver a procesar un documento descarta sus correcciones. La app guarda la revisión de cada documento en `st.session_state["document_reviews"]`, con el JSON corregido (`entities`), la marca (`validated`) y la copia del JSON de la última validación (`validated_entities`), que es la que usa la consulta.

Las respuestas del chat anteriores a una validación se quedan en el historial como estaban. La comparación de los campos extraídos con la verdad de referencia no está en la app: la hace `script/evaluar_metricas.py`.

#### Integración frontend-backend

La interfaz usa estas funciones de `src/procesamiento_documental/integraciones.py`:

| Función | Entrada | Respuesta | Uso |
|---|---|---|---|
| `procesar_documento(client, imagen)` | Cliente de Groq y bytes de la imagen | `ResultadoProcesamiento` | Clasifica, extrae y valida con `process_document()`. Un fallo del modelo no lanza excepción: queda en `error` y `error_stage`, y su explicación en castellano en `error_message`. |
| `proponer_perfil(client, bloques_ocr)` | Cliente y bloques OCR | `DocumentProfile` sin guardar | Convierte la propuesta del modelo en un perfil validado que la persona puede editar. |
| `detectar_perfil(client, perfiles, bloques_ocr)` | Cliente, perfiles guardados y bloques OCR | `DocumentProfile` o `None` | Pide al modelo elegir el perfil que encaja con el documento; `None` si ninguno encaja o si responde un id que no existe. |
| `extraer_con_perfil(client, perfil, bloques_ocr)` | Cliente, perfil y bloques OCR | Datos, validación, referencias OCR y `ModelResponse` | Extrae según el JSON Schema del perfil y rechaza rutas o IDs de evidencia inválidos. |
| `responder_pregunta(pregunta, resultado, historial, entidades_validadas)` | Pregunta, resultado procesado, historial de la conversación y, si lo hay, el JSON validado por una persona | `ResultadoPregunta` | Traduce la pregunta a rutas JSON, las resuelve en Python y responde con los valores encontrados y sus evidencias. Con `entidades_validadas` responde con ese JSON en lugar del que extrajo el modelo. |
| `extraer_campo_adicional(imagen, nombre_campo, resultado)` | Bytes de la imagen, nombre del campo y resultado procesado | Objeto con el campo y su valor | Busca un dato visible en la imagen y lo conserva separado del esquema original. |

Las dos últimas, y `procesar_documento()` con una imagen no válida, lanzan `ErrorProcesamiento`. Su texto es el detalle técnico; `kind`, `status_code` y `error_code` son los del `ModelError` que lo causa (`ErrorProcesamiento.from_model_error()`) o un motivo `KIND_*` de `mensajes.py`, y `message` es el `UserMessage` que muestra la app.

`ResultadoProcesamiento` tiene estos campos:

| Campo | Contenido |
|---|---|
| `document_type` | El tipo predicho; `None` si falló la clasificación |
| `processing_seconds` | Suma de las latencias de las dos llamadas; `None` si alguna falló |
| `entities` | El JSON de la extracción, aunque no cumpla el esquema; `None` si no hubo validación |
| `validation` | El `ValidationResult` de `validate_extraction()`, o `None` |
| `classification`, `extraction` | Las dos `ModelResponse`, con su latencia, sus tokens y sus intentos, o `None` |
| `error`, `error_stage` | El error técnico, tal como lo da Groq, y su etapa (`classification` o `extraction`), o `None` |
| `error_message` | El `UserMessage` de `model_error_message()` que la app muestra en lugar del error técnico, o `None` |
| `additional_fields` | Campos pedidos bajo demanda en la consulta, separados de `entities` |

La app crea el cliente una sola vez con `ModelClient.from_env()` y se lo pasa a `procesar_documento()`. `responder_pregunta()` envía el prompt base, el JSON del documento, el historial reciente y la pregunta (no la imagen). Groq devuelve una intención y las rutas JSON candidatas, no una respuesta factual. Python comprueba que las rutas existan, obtiene sus valores y redacta la respuesta con esos valores; así, el modelo no puede cambiar el dato al parafrasearlo. Si falta un valor o la pregunta es ambigua, el chat pide una aclaración y puede sugerir rutas como `hospital.name`. Las preguntas ajenas al documento se rechazan. Si la pregunta pide un resumen del documento, Groq devuelve la acción `summary` sin rutas y Python redacta el resumen con los valores del JSON. Este flujo solo recupera valores explícitos del JSON: no calcula ni deduce datos. Si recibe el JSON validado, envía ese JSON en lugar del que extrajo el modelo y calcula con `entity_changes()` los cambios entre los dos, que no viajan a Groq. Cada evidencia sobre `entities` vuelve con una clave `changes` si la afecta algún cambio: uno en su mismo campo, en uno que lo contiene (`procedures` para `procedures.0.desc`) o en uno contenido en él. La respuesta dice entonces que una persona corrigió el campo y qué valor había extraído el modelo, sin depender de que Groq lo mencione. La app ejecuta RapidOCR localmente al procesar el documento y conserva las líneas con sus cajas en la sesión; al mostrar una respuesta, asocia los valores de sus evidencias con el texto OCR y dibuja las cajas encontradas. En campos corregidos intenta localizar primero el valor original del modelo, que es el que aparece en la imagen. Una coincidencia dudosa o inexistente se muestra como no localizada, nunca como una caja estimada. `extraer_campo_adicional()` sí envía la imagen para localizar el campo solicitado; si no está visible, muestra un error. Si una persona ya corrigió y validó ese campo, devuelve su valor validado y no el que lee el modelo en la imagen: lo reconoce porque el nombre pedido es la ruta del campo (`patient.name`, sin llamar a Groq), porque una consulta al JSON validado, sin la imagen, lo relaciona con un campo corregido («nombre del paciente» con `patient.name`; solo se hace si hay correcciones) o porque el modelo lee el valor original que se corrigió; si la persona lo dejó sin dato, informa de ello. La app les pasa su mismo cliente en `model_client`; sin él, lo crean desde el entorno. Para perfiles genéricos, la extracción devuelve IDs OCR asociados a cada ruta y la interfaz resalta los bloques en su página.

Lanza la aplicación desde la raíz del repositorio:

```bash
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

#### Demostración de fallos

En un uso normal casi nunca se ve cómo responde la app cuando algo falla. Para enseñarlo en una presentación, lánzala en modo demostración:

```powershell
$env:DEMO_ERRORES = "1"
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

Con `DEMO_ERRORES=1`, cada URL con `?fallo=<escenario>` simula ese fallo. La app usa un cliente simulado (`SimulatedClient`) que no llama a Groq ni gasta cuota: clasifica cualquier imagen como factura, devuelve una factura de ejemplo y solo falla en la etapa del escenario. Por eso, en los escenarios del chat y del campo adicional, el documento se procesa bien y el fallo llega después. Funciona sin `GROQ_API_KEY` y sin conexión. La única marca en la interfaz es una línea bajo el título, «Modo demostración: fallo simulado…», y no se añade ningún botón.

La URL sin `?fallo=` es la app normal, con Groq. Así, durante la presentación, una pestaña del navegador puede enseñar el funcionamiento real y otras, cada una con su escenario, los fallos. Cada pestaña tiene su propia sesión. Un nombre que no existe se indica en esa misma línea, junto con la lista de escenarios, y la app funciona con normalidad. Sin `DEMO_ERRORES`, el parámetro se ignora.

| Escenario | Qué simula | Cómo verlo | URL |
|---|---|---|---|
| `sin-clave` | La app arranca sin `GROQ_API_KEY`. | Abrir la app | `http://localhost:8501/?fallo=sin-clave` |
| `clave-invalida` | Groq no acepta la clave de acceso (401). | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=clave-invalida` |
| `modelo-inexistente` | `GROQ_MODEL` nombra un modelo que no existe (404). | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=modelo-inexistente` |
| `cuota` | Se ha agotado el límite de uso de Groq (429). | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=cuota` |
| `sin-conexion` | No hay conexión a internet. | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=sin-conexion` |
| `groq-caido` | Groq tiene un problema temporal (503). | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=groq-caido` |
| `imagen-grande` | La imagen es demasiado grande para Groq (413). | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=imagen-grande` |
| `no-reconocido` | El modelo no reconoce el documento como factura ni como informe de alta. | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=no-reconocido` |
| `json-invalido` | La extracción sigue sin ser JSON válido tras los 3 intentos (400). | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=json-invalido` |
| `error-inesperado` | Un fallo del propio código al extraer los datos. | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=error-inesperado` |
| `ocr` | El OCR local no puede leer la imagen. | Pulsar «Procesar documento» | `http://localhost:8501/?fallo=ocr` |
| `consulta-cuota` | Se agota el límite de uso de Groq al preguntar en el chat (429). | Procesar el documento y preguntar en el chat | `http://localhost:8501/?fallo=consulta-cuota` |
| `consulta-sin-conexion` | Se pierde la conexión al preguntar en el chat. | Procesar el documento y preguntar en el chat | `http://localhost:8501/?fallo=consulta-sin-conexion` |
| `consulta-modelo-inexistente` | El modelo deja de estar disponible al preguntar en el chat (404). | Procesar el documento y preguntar en el chat | `http://localhost:8501/?fallo=consulta-modelo-inexistente` |
| `consulta-groq-caido` | Groq tiene un problema temporal al preguntar en el chat (503). | Procesar el documento y preguntar en el chat | `http://localhost:8501/?fallo=consulta-groq-caido` |
| `consulta-respuesta-invalida` | El modelo responde al chat con un texto que no es JSON. | Procesar el documento y preguntar en el chat | `http://localhost:8501/?fallo=consulta-respuesta-invalida` |
| `consulta-error-inesperado` | Un fallo del propio código al responder en el chat. | Procesar el documento y preguntar en el chat | `http://localhost:8501/?fallo=consulta-error-inesperado` |
| `campo-cuota` | Se agota el límite de uso de Groq al pedir un campo adicional (429). | Procesar el documento y pulsar «Extraer campo de la imagen» | `http://localhost:8501/?fallo=campo-cuota` |
| `campo-groq-caido` | Groq tiene un problema temporal al pedir un campo adicional (503). | Procesar el documento y pulsar «Extraer campo de la imagen» | `http://localhost:8501/?fallo=campo-groq-caido` |
| `campo-no-encontrado` | El modelo no encuentra en la imagen el campo pedido. | Procesar el documento y pulsar «Extraer campo de la imagen» | `http://localhost:8501/?fallo=campo-no-encontrado` |

Un fichero que no es JPEG no necesita simulación: basta con subir un fichero cualquiera con extensión `.jpg`.
