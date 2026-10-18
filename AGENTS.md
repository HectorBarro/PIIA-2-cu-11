# AGENTS.md

## Antes de actuar
- Lee `README.md` para el contexto del proyecto.
- Si el cambio afecta a varias piezas, lee `ARCHITECTURE.md`.
- Los ADRs aplicables viven en `decisions/`, uno por decisión. Fíltralos por su frontmatter antes de abrir el cuerpo.
- Si la tarea tiene una spec en `specs/`, úsala como encargo: está terminada cuando se cumplen sus criterios de aceptación.

## Reglas verificables
- Antes de terminar, ejecuta `ruff check .` y `ruff format --check .`. Una tarea con alguno en rojo no está terminada.
- El código reutilizable vive en `src/`. Los notebooks llaman a funciones de `src/`, no las definen.
- No escribas en el código la API key ni el nombre del modelo de Groq: se leen de las variables de entorno `GROQ_API_KEY` y `GROQ_MODEL`.
- No modifiques nada en `data/raw/`. Los datos derivados van a `data/processed/`.
- La documentación del repositorio se escribe en castellano.

## No modificar sin consultar
- `decisions/` (ADRs existentes)
- `data/raw/`
