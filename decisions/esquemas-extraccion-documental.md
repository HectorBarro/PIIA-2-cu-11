---
description: Define los esquemas JSON independientes para facturas médicas e informes de alta.
state: Aceptado
---

# ADR — Esquemas de extracción documental

## Decisión

El sistema utilizará dos esquemas JSON independientes:

- `bill`, definido en `src/Hospital_Bill.json`.
- `discharge_summary`, definido en `src/Discharge_Summary.json`.

Los esquemas tienen estructuras y campos propios para cada tipo documental.
`bill` incluye, entre otros, `insurance`, `financials` y los campos `cpt` y
`price` de sus procedimientos. `discharge_summary` incluye `hospital_course`,
`medications` y procedimientos con su propia estructura. Cada esquema sigue
los datos de referencia y los ejemplos proporcionados por el dataset.

Los archivos seguirán JSON Schema Draft 2020-12 y se utilizarán para describir
y validar las respuestas estructuradas del modelo.

Cada respuesta deberá mantener todas las claves obligatorias del esquema
correspondiente. Cuando un campo no aparezca en la imagen o no pueda
identificarse, se representará con el valor `null`.

No se permitirán propiedades adicionales que no estén definidas en el esquema.

Los esquemas siguen las referencias depuradas de `data/processed/`. La evaluación
compara todos sus valores no nulos: un valor de referencia ausente en la
extracción cuenta como error, incluso si su visibilidad no se ha verificado.
Las referencias originales de `data/raw/` no se usan para puntuar la extracción.

## Motivación

Las facturas médicas y los informes de alta son clases documentales
diferentes. Mantener un esquema independiente para cada una evita imponer una
estructura común y permite que cada definición evolucione de forma separada.

El uso de JSON Schema permite validar automáticamente las respuestas del
modelo, comprobar los tipos de datos y detectar propiedades inesperadas.

Mantener las claves obligatorias con valor `null` cuando no haya datos facilita
la validación, la edición humana en Streamlit, la exportación y la evaluación
frente a la verdad de referencia.

Los ejemplos de esquemas proporcionados por el dataset son la fuente utilizada
para diferenciar las dos clases. Los CSV depurados eliminan los campos ajenos a
cada tipo y constituyen la referencia elegida para la evaluación. La visibilidad
de sus valores debe comprobarse mediante revisión humana si existen dudas.

## Consecuencias

- El cliente de Groq deberá seleccionar el esquema según la clase documental.
- La validación deberá aplicar el esquema correspondiente a cada respuesta.
- Los cambios futuros en los campos deberán actualizar el archivo de esquema
  correspondiente.
- La aplicación y los scripts de evaluación deberán conservar los nombres de
  campo definidos en los esquemas.
- Una respuesta con propiedades no definidas será inválida.
- Un `null` en la extracción se contabiliza como ausencia si la referencia
  depurada contiene un valor. Las referencias nulas no se puntúan.

## Referencias

- [`src/Hospital_Bill.json`](../src/Hospital_Bill.json)
- [`src/Discharge_Summary.json`](../src/Discharge_Summary.json)
- [`specs/prueba-modelo-groq.md`](../specs/prueba-modelo-groq.md)
