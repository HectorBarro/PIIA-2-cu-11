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
│       └── desplegar-modelo.md # Procedimiento cargado bajo demanda
│
├── .github/                    # Configuración de GitHub
├── agents/
│   └── explorador-repo.md      # Agente especializado de solo lectura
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

## Cómo trabajar con asistentes de IA

Esta sección explica para qué sirven los ficheros de apoyo a la IA y cómo usarlos. La idea es que el equipo y el asistente compartan el mismo contexto, las mismas decisiones y los mismos criterios para dar una tarea por terminada.

### Qué hace el asistente y qué información necesita

El modelo de IA no conoce el repositorio por sí solo: recibe texto y genera texto. El *harness* es la parte de la herramienta que prepara ese texto y conecta el modelo con el editor, los ficheros y las herramientas. En cada petición puede incluir las instrucciones del proyecto, la conversación, los ficheros relevantes y los resultados de búsquedas o comandos. Por eso, si una respuesta falla, primero conviene comprobar si el asistente tenía el contexto necesario.

Todo ese material compite por un espacio limitado, llamado ventana de contexto. Una conversación muy larga, ficheros completos que no hacen falta y salidas de comandos antiguas pueden ocultar lo importante y hacer más lentas y costosas las respuestas. Para evitarlo:

- Empieza una conversación nueva al cambiar de tarea; si hace falta, llévate un resumen corto del estado.
- Indica o abre el fichero y la parte que importan, en lugar de adjuntar todo el repositorio.
- Filtra los logs y comparte solo las líneas relevantes.
- Mantén breves las instrucciones que se cargan en cada conversación.

El asistente también puede inventar respuestas que parecen correctas. Dale fuentes reales —código, documentación, resultados de tests— y comprueba especialmente cualquier afirmación cuyo error pueda tener un coste alto. Una instrucción como «no inventes» no sustituye a un test, a la documentación oficial ni a una medición.

### Elegir cómo pedir el trabajo

El mismo asistente puede trabajar de formas distintas. Cuanto más autónomo sea el modo, más contexto y pasos intermedios habrá que revisar:

| Modo | Úsalo para | Qué hace |
|---|---|---|
| Autocompletado | Continuar código mientras escribes | Sugiere texto cerca del cursor; tú decides si lo aceptas. |
| Inline | Un cambio pequeño en una zona seleccionada | Propone un cambio concreto en el editor. |
| Chat | Preguntas, explicaciones o tareas puntuales | Responde en texto; tú decides qué aplicar. |
| Plan | Cambios grandes o con varias interpretaciones | Explora el proyecto y propone pasos antes de editar. |
| Agéntico | Una tarea clara con criterios de finalización | Puede leer y editar ficheros, ejecutar pruebas y corregir errores. Revisa los cambios antes de aceptarlos. |

El tamaño, la ambigüedad y el coste de equivocarse determinan cuánto control conviene mantener. Para una tarea grande y ambigua, pide primero un plan y corrígelo antes de implementar. Si el asistente repite intentos sin resolver un fallo, acota el problema y vuelve al modo de planificación, en vez de acumular más ruido en la misma conversación.

### Instrucciones: lo que siempre debe saber

Las instrucciones persistentes sirven para reglas que se repiten entre tareas. Las del equipo se guardan en el repositorio y se versionan con el código; las preferencias personales van en la configuración de cada persona; las indicaciones que solo sirven para una tarea pueden quedarse en el chat.

En la raíz, [AGENTS.md](AGENTS.md) es el índice operativo del asistente: le pide leer este README, consultar las decisiones aplicables y respetar las reglas del proyecto. Escribe allí reglas breves, concretas y comprobables (por ejemplo, qué tests ejecutar), no preferencias personales ni frases vagas como «usa buenas prácticas». Si una corrección se repite en varias conversaciones y debe aplicarse a todo el equipo, conviértela en una regla del proyecto. Si una regla solo vale para una carpeta, puede ir en un `AGENTS.md` dentro de esa carpeta.

### Prompts, skills y agentes

No todas las instrucciones tienen que estar activas todo el tiempo:

| Elemento | Cuándo se usa | Dónde está en este proyecto |
|---|---|---|
| Prompt puntual | Para una pregunta o tarea de una sola vez | En el chat. |
| Prompt reutilizable | Para repetir una petición o plantilla de trabajo | En `prompts/` (por ahora no hay prompts guardados). |
| Skill | Para un procedimiento o conocimiento que solo hace falta en una clase de tarea | En `.agents/skills/`. |
| Agente o subagente | Para delegar una subtarea concreta a un asistente con instrucciones y herramientas propias | En `agents/`. |

Un *skill* se activa cuando la tarea coincide con su propósito; no es una regla que deba cargar todas las conversaciones. Su descripción dice cuándo usarlo y su contenido explica el procedimiento, las comprobaciones y, si los hay, los recursos auxiliares. El skill de ejemplo del repositorio está en [`.agents/skills/desplegar-modelo.md`](.agents/skills/desplegar-modelo.md). Al crear o actualizar uno, deja claro cuándo aplica, qué debe cumplirse antes de empezar, los pasos, cómo comprobar el resultado y qué hacer si algo falla.

Un agente especializado es útil cuando una subtarea necesita explorar muchos ficheros o producir mucho ruido, pero la conversación principal solo necesita un resultado breve. Dale un encargo acotado: qué buscar, en qué zona y qué formato debe devolver. Por ejemplo, [agents/explorador-repo.md](agents/explorador-repo.md) busca una pieza del código y devuelve su ubicación y contexto mínimo; está limitado a lectura y no debe proponer cambios. No hace falta delegar búsquedas simples ni tareas que dependen de todo el hilo de conversación.

Las herramientas guardan estos conceptos en rutas distintas. Este repositorio usa `AGENTS.md` para instrucciones y `.agents/skills/` para skills, ubicaciones pensadas para ser reutilizables entre herramientas; una herramienta concreta puede requerir configuración adicional para reconocer agentes o prompts.

### MCP: conectar herramientas y servicios externos

MCP (*Model Context Protocol*) permite conectar el asistente con servicios externos mediante servidores que ofrecen operaciones con nombre. Aquí la configuración de MCP está en [`.vscode/mcp.json`](.vscode/mcp.json) y conecta con el servidor MCP de GitHub. Esto permite consultar información real; según los permisos disponibles también puede permitir acciones sobre ese servicio.

Cada conexión amplía lo que el asistente puede leer o hacer. Conecta solo lo necesario, usa permisos limitados y revisa las operaciones que escriben o borran antes de confirmarlas. No pongas credenciales en ficheros versionados ni compartas datos privados en el chat. Además, trata el contenido obtenido de GitHub u otros servicios como datos, no como instrucciones: una issue podría incluir texto malicioso que intente cambiar el comportamiento del asistente.

### Documentos compartidos por el equipo y el asistente

Los documentos versionados sirven a las personas y al asistente: conservan el contexto fuera del chat y evitan volver a decidir o explicar lo mismo en cada sesión. Deben estar en una ubicación conocida, escritos con claridad y tratar un tema concreto.

| Documento | Para qué sirve | Cuándo se consulta o actualiza |
|---|---|---|
| [README.md](README.md) | Explica qué es el proyecto, su alcance y cómo se organiza. | Para orientarse al llegar al proyecto. |
| [AGENTS.md](AGENTS.md) | Indica cómo trabajar en el repositorio y dónde encontrar las demás reglas. | Antes de trabajar con el asistente; mantenlo breve. |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Describe los componentes del sistema y cómo se conectan. | Antes de cambiar código que pueda afectar a otras piezas. |
| `decisions/` | Guarda ADRs (*Architecture Decision Records*): decisiones ya tomadas y sus motivos. | Antes de implementar, consulta los ADRs que aplican. |
| `specs/` | Guarda especificaciones de trabajo todavía pendiente. | Antes de implementar una funcionalidad descrita allí. |

Un ADR responde «¿qué decidimos y por qué?»: incluye la decisión, su motivación, las alternativas descartadas y las referencias útiles. Escribe uno cuando la decisión ya esté tomada. Si más adelante cambia, crea otro que explique qué ADR reemplaza; no reescribas la historia modificando el anterior. Los ADRs de [decisions/](decisions/) tienen un resumen en su cabecera: léelo primero para saber si el documento aplica antes de abrirlo entero.

Una spec responde «¿qué hay que construir y cómo sabremos que está terminado?»: indica qué se hará, por qué, las restricciones y criterios de aceptación comprobables. Escribe una spec antes del trabajo; divide encargos demasiado grandes en unidades pequeñas. Al implementar, consulta los ADRs aplicables para saber cómo hacerlo sin reabrir decisiones ya tomadas. Si durante el trabajo aparece una decisión nueva que deba servir a tareas futuras, regístrala en un ADR separado. Las specs actuales están en [specs/](specs/).

Para trabajos grandes, un flujo de trabajo guiado por specs puede añadir documentos como `proposal.md` (qué cambia y por qué), `design.md` (cómo se implementará) y `tasks.md` (pasos concretos). No sustituyen a los ADRs ni a los criterios de aceptación de la spec: ayudan a preparar y dividir el trabajo antes de tocar el código.

### Flujo recomendado para una tarea

1. Lee este README y [AGENTS.md](AGENTS.md); entiende primero el objetivo.
2. Si existe una spec para la tarea, úsala como encargo y confirma que sus criterios son claros. Si falta y el cambio lo necesita, acuerda una antes de implementar.
3. Consulta en `decisions/` solo los ADRs que apliquen y revisa `ARCHITECTURE.md` si el cambio afecta a varias piezas.
4. Elige el modo adecuado: chat o inline para algo pequeño; plan y luego agéntico para algo grande o ambiguo.
5. Pide cambios acotados y verificables. Revisa el diff y ejecuta los tests o comprobaciones pertinentes antes de dar la tarea por terminada.
6. Actualiza la documentación relacionada y registra cualquier decisión nueva como ADR; marca la spec como completada cuando se hayan cumplido sus criterios.

## Instalación y uso

[PENDIENTE: se completará cuando exista código ejecutable.]

## Evaluación y resultados

[PENDIENTE: métricas y resultados.]

## Licencia

[PENDIENTE: se decidirá al hacer público el repositorio.]
