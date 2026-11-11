---
description: Define los esquemas JSON independientes para facturas médicas e informes de alta, solo con los campos visibles en las imágenes, y la verdad de referencia limpia con la que se evalúa.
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

<<<<<<< HEAD
Los esquemas siguen las referencias depuradas de `data/processed/`. La evaluación
compara todos sus valores no nulos: un valor de referencia ausente en la
extracción cuenta como error, incluso si su visibilidad no se ha verificado.
Las referencias originales de `data/raw/` no se usan para puntuar la extracción.
=======
Cada esquema contiene solo los campos que aparecen en las imágenes de su tipo.
Los campos de la verdad de referencia original que no se ven en ellas se quitan
del esquema y de la verdad de referencia:

| Tipo | Campos que se quitan |
|---|---|
| `bill` | `medications` |
| `discharge_summary` | `hospital.address`, `hospital.npi`, `cpt` y `price` de cada procedimiento, `insurance`, `financials` |

La verdad de referencia sin esos campos se genera con
`Notebooks/limpieza_datos.ipynb` a partir de los CSV de `data/raw/`, que no se
modifican, y se guarda en `data/processed/`. La ingesta y la evaluación usan
esa verdad limpia, no la original. Cada esquema debe tener los mismos campos y
tipos que la verdad limpia de su tipo.
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76

## Motivación

Las facturas médicas y los informes de alta son clases documentales
diferentes. Mantener un esquema independiente para cada una evita imponer una
estructura común y permite que cada definición evolucione de forma separada.

El uso de JSON Schema permite validar automáticamente las respuestas del
modelo, comprobar los tipos de datos y detectar propiedades inesperadas.

Mantener las claves obligatorias con valor `null` cuando no haya datos facilita
la validación, la edición humana en Streamlit, la exportación y la evaluación
frente a la verdad de referencia.

<<<<<<< HEAD
Los ejemplos de esquemas proporcionados por el dataset son la fuente utilizada
para diferenciar las dos clases. Los CSV depurados eliminan los campos ajenos a
cada tipo y constituyen la referencia elegida para la evaluación. La visibilidad
de sus valores debe comprobarse mediante revisión humana si existen dudas.
=======
El `json_data` de los CSV originales contiene, para cada tipo, campos que no
aparecen en ninguna de sus imágenes. Si se conservaran, el modelo solo podría
devolverlos como `null` y la evaluación los contaría como fallos, de modo que
las métricas no reflejarían cómo lee el modelo los documentos. Quitarlos del
esquema y de la verdad de referencia hace que todo lo que se evalúa sea
observable en la imagen.

Esta decisión sustituye a la anterior, que conservaba esos campos en el esquema
y dejaba para la evaluación distinguir los no observables.
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76

## Consecuencias

- El cliente de Groq deberá seleccionar el esquema según la clase documental.
- La validación deberá aplicar el esquema correspondiente a cada respuesta.
- Los cambios futuros en los campos deberán actualizar el archivo de esquema
  correspondiente.
- La aplicación y los scripts de evaluación deberán conservar los nombres de
  campo definidos en los esquemas.
- Una respuesta con propiedades no definidas será inválida.
<<<<<<< HEAD
- Un `null` en la extracción se contabiliza como ausencia si la referencia
  depurada contiene un valor. Las referencias nulas no se puntúan.
=======
- La evaluación compara con la verdad de referencia limpia de
  `data/processed/`. Un `null` en un campo que esa verdad sí tiene cuenta como
  fallo, porque el campo es visible en la imagen.
- Si cambia un esquema, hay que regenerar la verdad limpia con el notebook para
  que sigan teniendo los mismos campos.
- Las tablas, la edición y la exportación de la aplicación dependen del tipo
  documental: una factura no tiene medicamentos y los procedimientos de un
  informe de alta solo tienen descripción.
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76

## Referencias

- [`src/Hospital_Bill.json`](../src/Hospital_Bill.json)
- [`src/Discharge_Summary.json`](../src/Discharge_Summary.json)
- [`specs/prueba-modelo-groq.md`](../specs/prueba-modelo-groq.md)
- [`Notebooks/limpieza_datos.ipynb`](../Notebooks/limpieza_datos.ipynb)
