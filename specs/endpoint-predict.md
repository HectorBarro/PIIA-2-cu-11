# Spec — Endpoint de predicción de fraude

## Qué construir

Un endpoint `POST /predict` que recibe 12 features de una transacción y devuelve la puntuación de fraude del modelo en producción.

## Por qué
La app necesita puntuar transacciones en tiempo real antes de autorizarlas.

## Restricciones
- Responde en menos de 200 ms.
- Si falta un campo, devuelve 400 con el nombre del campo que falta.

## Criterios de aceptación
- F1-score ≥ 0.80 en el set de test.
- Los tests de la API pasan en CI.