# Sistema de procesamiento documental mediante IA

> Proyecto Integrador de IA II · Grado en Inteligencia Artificial · USC · Curso 2026/27
> Caso de uso CU-11, propuesto por SDG Group

> **Estado:** en fase inicial. Aún no existe código.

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

Para probar una llamada multimodal a Groq con una imagen JPEG de `data/raw/`, ejecuta desde la raíz:

```bash
.\.venv\Scripts\python.exe -m procesamiento_documental.prueba_api
```

El script envía el primer JPEG encontrado en orden alfabético al modelo indicado en `GROQ_MODEL`
y muestra la descripción que devuelve. La imagen se envía a la API online de Groq.

Para probar los prompts de clasificación y extracción antes de integrarlos en Streamlit:

```powershell
.\.venv\Scripts\python.exe tests\envio_imagenes_groq.py
```

Este script usa una imagen JPEG de `data/raw/`, reutiliza los prompts y esquemas de
`src/procesamiento_documental/prompts.py` y muestra ambas respuestas. La imagen se envía a Groq.

Antes de subir cambios:

```bash
ruff check .
ruff format --check .
```

[PENDIENTE: cómo lanzar la app y la evaluación, cuando existan.]
