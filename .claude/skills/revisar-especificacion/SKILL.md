---
name: revisar-especificacion
description: Revisa una spec de specs/ antes de implementarla y señala lo que falta para que un asistente pueda ejecutarla sin reinterpretarla. Úsalo cuando alguien pida revisar, validar o mejorar una spec, o antes de implementar una spec nueva.
---

# Revisar una especificación

## Cuándo usar este skill
Antes de implementar una spec de `specs/`, o cuando alguien pida revisarla. No sirve para revisar código ni ADRs.

## Comprobaciones
Lee la spec, `README.md` y los ADRs de `decisions/` que apliquen (filtrados por su frontmatter). Comprueba, en este orden:

1. **Secciones.** Tiene «Qué construir», «Por qué», «Restricciones» y «Criterios de aceptación».
2. **Criterios verificables.** Cada criterio se comprueba con un comando, un test, una métrica con umbral o un fichero que debe existir. «Que funcione bien» no vale.
3. **Tamaño.** Cabe en una sesión de trabajo o en pocas. Si no, propón cómo dividirla.
4. **Coherencia con los ADRs.** No contradice ni reabre ninguna decisión de `decisions/`. Si necesita una decisión que ningún ADR cubre, señálala como ADR por escribir.
5. **Coherencia con el alcance.** No pide nada que el `README.md` deja fuera.
6. **No es un ADR.** Si discute alternativas sobre algo ya decidido, es un ADR mal ubicado.

## Al terminar
Devuelve una lista de problemas, cada uno con la sección afectada y una corrección concreta. Si no hay problemas, dilo en una línea. No edites la spec salvo que te lo pidan.
