# Sistema de procesamiento documental mediante IA

> Proyecto Integrador de IA II · Grado en Inteligencia Artificial · USC · Curso 2026/27
> Caso de uso CU-11, propuesto por SDG Group

> **Estado:** en fase inicial. Aún no existe código; este README define el proyecto antes de implementarlo.

## Qué es

Este proyecto implementa un sistema de procesamiento documental basado en modelos de inteligencia artificial multimodales, presentado a través de una interfaz web interactiva. Estos modelos pueden adaptarse a nuevos documentos, formatos y problemas sin un fine-tuning específico, lo que permite construir sistemas de hiperautomatización del tratamiento de documentos.

El problema que resuelve es el trabajo manual y repetitivo con documentación empresarial (identificar información relevante, clasificar documentos, comprobar requisitos, etc.). La interfaz web demuestra cómo estos enfoques pueden aumentar la eficiencia de una empresa.

## Motivación

[PENDIENTE: por qué habéis elegido este proyecto y qué queréis conseguir al terminarlo.]

## Alcance

### Dentro del proyecto

- Una interfaz web interactiva para demostrar las capacidades del sistema.
- Casos de uso de procesamiento documental. El enunciado propone, a modo de ejemplo:
  - Generales: detección de entidades específicas, clasificación documental.
  - Específicos: validación de requisitos regulatorios, generación de documentación de propósito específico, detección de fraude.
- [PENDIENTE: lista cerrada de los casos de uso que se implementarán.]

### Fuera del proyecto

- [PENDIENTE: qué queda explícitamente excluido.]

## Equipo

| Nombre | Rol | Contacto |
|---|---|---|
| Héctor Barro | [PENDIENTE] | [PENDIENTE] |
| Alejandro Barros | [PENDIENTE] | [PENDIENTE] |
| Rodrigo Boquete | [PENDIENTE] | [PENDIENTE] |

**Tutor profesional (SDG Group):** Adriano Pezzi Fernández
**Tutor académico (USC):** [PENDIENTE]

## Datos y modelos

- **Datos:** conjuntos de documentos obtenidos de plataformas públicas como Hugging Face y Kaggle. [PENDIENTE: datasets concretos y licencias.]
- **Modelos:** modelos obtenidos de Hugging Face. [PENDIENTE: modelos concretos.]

## Tecnologías

- Python
- Interfaz web: [PENDIENTE: framework]

## Estructura del repositorio

```
.
├── README.md                   # Orientación general: qué es el proyecto, motivación y alcance
├── AGENTS.md                   # Instrucciones persistentes e índice operativo para el asistente
├── ARCHITECTURE.md             # Diagrama, componentes y flujo de datos del sistema
│
├── .vscode/
│   └── mcp.json               # Configuración de servidores MCP y herramientas
│
├── .agents/
│   └── skills/
│       ├── SKILL.md           # Procedimientos y conocimientos cargados bajo demanda
│       └── <scripts/assets>   # Recursos auxiliares del entorno
│
├── .github/                    # Configuración de GitHub
├── agents/                     # Subagentes especializados
├── prompts/                    # Prompts y comandos reutilizables
│
├── decisions/                  # Registros de decisiones de arquitectura (ADRs)
├── specs/                     # Especificaciones de tareas y funcionalidades
├── docs/                      # Documentación complementaria
│
├── data/
│   ├── raw/                   # Datos originales
│   └── processed/              # Datos procesados / preparados
│
├── Notebooks/                 # Jupyter Notebooks de análisis y experimentación
├── src/                       # Código fuente principal, modular y reutilizable
├── script/                    # Scripts auxiliares y tareas puntuales
├── output/                    # Resultados generados por el proyecto
├── mails/                     # Correos y comunicaciones relevantes
└── tests/                     # Tests automatizados y datos sintéticos (fixtures)
```

[PENDIENTE: describir qué contiene cada carpeta y fichero, incluida la ubicación y el contenido de las specs, cuando el repositorio esté creado.]

## Instalación y uso

[PENDIENTE: se completará cuando exista código ejecutable.]

## Evaluación y resultados

[PENDIENTE: métricas y resultados.]

## Licencia

[PENDIENTE: se decidirá al hacer público el repositorio.]
