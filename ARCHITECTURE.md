# Sistema de procesamiento documental mediante IA

## Qué es
[PENDIENTE]

## Motivación
[PENDIENTE]

## Alcance
[PENDIENTE]

## Equipo
alejandro.barros0@rai.usc.es
hector.barro@rai.usc.es
rodrigo.boquete@rai.usc.es

## Estructura
- [ARCHITECTURE.md](ARCHITECTURE.md): arquitectura de la solución.
- `decisions/`: ADRs con las decisiones de implementación.- `specs/`: especificación funcional de cada pieza.
- `src/`: pipeline de entrenamiento y servicio de predicción

## Diagrama

## Componentes
- **Modelo servido**: la versión de producción, cargada desde MLflow.
- **Pipeline de entrenamiento**: reentrena el modelo con datos recientes y registra cada versión con sus métricas.

## Flujo entre componentes

