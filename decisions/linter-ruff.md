---
description: Ruff es el único linter y formateador del código Python.
state: Aceptado
---

# ADR — Ruff como linter y formateador

## Decisión
Todo el código Python se revisa con `ruff check .` y se formatea con `ruff format .`. Su configuración irá en `pyproject.toml` cuando exista.

## Motivación
SDG lo indicó. Una sola herramienta, muy rápida, hace de linter y de formateador, así que el código de los tres sigue el mismo estilo y los asistentes de IA pueden comprobarlo con un comando antes de terminar.

## Alternativas consideradas
- Black más flake8 e isort. Rechazada: tres herramientas y tres configuraciones para lo que Ruff hace solo.

## Referencias
- https://docs.astral.sh/ruff/
