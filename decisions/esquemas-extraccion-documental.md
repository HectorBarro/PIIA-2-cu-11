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

No se eliminarán por ahora campos del esquema aunque algunos valores presentes
en los CSV de verdad de referencia no sean visibles en todas las imágenes.
Esos campos se conservarán para mantener la compatibilidad con el dataset y se
devolverán como `null` cuando no sean observables en la imagen.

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
para diferenciar las dos clases. Si los CSV locales contienen campos
adicionales respecto a esos ejemplos, esa discrepancia deberá resolverse antes
de implementar la evaluación.

El `json_data` de los CSV puede contener valores que no aparecen visualmente en
la imagen correspondiente. Por ello, la evaluación deberá distinguir entre un
campo cuyo valor se ha extraído incorrectamente y un campo que no es observable
en la imagen.

## Consecuencias

- El cliente de Groq deberá seleccionar el esquema según la clase documental.
- La validación deberá aplicar el esquema correspondiente a cada respuesta.
- Los cambios futuros en los campos deberán actualizar el archivo de esquema
  correspondiente.
- La aplicación y los scripts de evaluación deberán conservar los nombres de
  campo definidos en los esquemas.
- Una respuesta con propiedades no definidas será inválida.
- La evaluación no deberá penalizar automáticamente un `null` cuando el campo
  no sea visible en la imagen, aunque el CSV contenga un valor para él.

## Referencias

- [`src/Hospital_Bill.json`](../src/Hospital_Bill.json)
- [`src/Discharge_Summary.json`](../src/Discharge_Summary.json)
- [`specs/prueba-modelo-groq.md`](../specs/prueba-modelo-groq.md)
