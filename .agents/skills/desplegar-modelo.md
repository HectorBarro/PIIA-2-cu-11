--
name: desplegar-modelo
description: Despliega un modelo entrenado a producción:
registro, validación en staging, promoción y rollback.
Úsalo cuando un modelo validado pase a servir tráfico.
--


# Desplegar modelo a producción

## Cuándo usar este skill
Cuando un modelo ha pasado la evaluación offline y toca
ponerlo a servir tráfico real. No sirve para reentrenar.

## Antes de empezar
Para si falla alguna de estas tres:
- El modelo está registrado en MLflow con sus métricas.
- Su F1 en el set de test supera al del modelo en
producción. Si no, dilo y no sigas.
- `evaluar-sesgo` pasó sobre esta versión y ningún grupo
de `docs/grupos-protegidos.md` baja de su umbral.

## Procedimiento
1. `python scripts/registrar.py --run <run_id>` deja el
modelo en `Staging`. Anota la versión que devuelve.
2. `bash scripts/deploy.sh staging <version>`. Espera al
health check.
3. `bash scripts/validar-staging.sh <version>` repite las
500 transacciones de referencia. Pasa si ninguna se
desvía más de 0.01 y la latencia p95 baja de 200 ms.
4. `bash scripts/deploy.sh produccion <version>` mueve la
versión a `Production` y archiva la anterior.
5. Vigila quince minutos `fraude-produccion`. Si el error
sube del 1% o la distribución se mueve, haz rollback.

## Rollback
`bash scripts/rollback.sh` devuelve la versión anterior a
`Production` en menos de un minuto. Ante la duda,
rollback primero y se investiga después.

## Al terminar
Deja en el PR: la versión desplegada, el F1 anterior y el
nuevo, el resultado de `validar-staging.sh` y la hora del
despliegue. Si hubo rollback, di qué lo disparó.
