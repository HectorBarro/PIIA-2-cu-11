---
description: Define los esquemas JSON independientes para facturas médicas e informes de alta.
state: Aceptado
---

# ADR — Esquemas de extracción documental

## Decisión

El sistema utilizará dos esquemas JSON independientes:

- `bill`, definido en `src/Hospital_Bill.json`.
- `discharge_summary`, definido en `src/Discharge_Summary.json`.

Los archivos seguirán JSON Schema Draft 2020-12 y se utilizarán para describir
y validar las respuestas estructuradas del modelo.

Cada respuesta deberá mantener todas las claves obligatorias del esquema
correspondiente. Cuando un campo no aparezca en la imagen o no pueda
identificarse, se representará con el valor `null`.

No se permitirán propiedades adicionales que no estén definidas en el esquema.

El esquema de `bill` incluirá `hospital_course` porque este campo aparece en
los CSV de verdad de referencia locales, aunque no aparezca en el ejemplo
publicado del dataset.

## Motivación

Las facturas médicas y los informes de alta son clases documentales
diferentes. Mantener un esquema independiente para cada una evita imponer una
estructura común y permite que cada definición evolucione de forma separada.

El uso de JSON Schema permite validar automáticamente las respuestas del
modelo, comprobar los tipos de datos y detectar propiedades inesperadas.

Mantener las claves obligatorias con valor `null` cuando no haya datos facilita
la validación, la edición humana en Streamlit, la exportación y la evaluación
frente a la verdad de referencia.

Los CSV locales son la fuente de verdad utilizada para la evaluación del
proyecto. Por ese motivo, la presencia de `hospital_course` en esos datos
prevalece sobre su ausencia en el ejemplo de la web del dataset.

## Consecuencias

- El cliente de Groq deberá seleccionar el esquema según la clase documental.
- La validación deberá aplicar el esquema correspondiente a cada respuesta.
- Los cambios futuros en los campos deberán actualizar el archivo de esquema
  correspondiente.
- La aplicación y los scripts de evaluación deberán conservar los nombres de
  campo definidos en los esquemas.
- Una respuesta con propiedades no definidas será inválida.

## Referencias

- [`src/Hospital_Bill.json`](../src/Hospital_Bill.json)
- [`src/Discharge_Summary.json`](../src/Discharge_Summary.json)
- [`specs/prueba-modelo-groq.md`](../specs/prueba-modelo-groq.md)
