# PIIA-2-cu-11
Sistema de procesamiento documental mediante IA

# Esquema del directorio:

mi-proyecto/
│
├── README.md                   # Orientación general: qué es el proyecto, motivación y alcance
├── AGENTS.md                   # Instrucciones persistentes e índice operativo para el asistente
├── ARCHITECTURE.md             # Diagrama, componentes y flujo de datos del sistema
│
├── .vscode/
│   └── mcp.json                # Configuración de servidores MCP y herramientas
│
├── .agents/
│   └── skills/                 # Procedimientos y conocimientos cargados bajo demanda
│       └── <nombre-skill>/
│           ├── SKILL.md
│           └── <scripts/assets>
│
├── .github/                    # Configuración de GitHub
│   ├── agents/                 # Subagentes especializados
│   └── prompts/                # Prompts y comandos reutilizables
│
├── decisions/                  # Registros de decisiones de arquitectura (ADRs)
├── specs/                      # Especificaciones de tareas y funcionalidades
├── docs/                       # Documentación complementaria
│
├── data/                       # Datos del proyecto
│   ├── raw/                    # Datos originales
│   └── processed/              # Datos procesados / preparados
│
├── Notebooks/                  # Jupyter Notebooks de análisis y experimentación
│
├── src/                        # Código fuente principal, modular y reutilizable
│
├── script/                     # Scripts auxiliares y tareas puntuales
│
├── output/                     # Resultados generados por el proyecto
│
├── mails/                      # Correos y comunicaciones relevantes
│
└── tests/                      # Tests automatizados y datos sintéticos (fixtures)