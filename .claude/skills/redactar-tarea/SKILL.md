---
name: redactar-tarea
description: Redacta la descripción de una tarea para el tablón de GitHub del proyecto (Descripción, Alcance, Fuera de alcance, DoR y DoD), lista para copiar y pegar en la tarjeta. Úsala siempre que alguien pida crear, escribir, preparar o partir una tarea, tarjeta, issue o ticket del tablón, convertir una spec de specs/ (o una parte de ella) en tareas, o definir el DoR/DoD de un trabajo, aunque no diga «tablón» ni «tarjeta».
---

# Redactar una tarea para el tablón

El tablón de GitHub reparte el trabajo entre varias personas y asistentes. Una tarjeta buena se puede coger sin preguntar nada: dice qué cambia, de dónde sale el encargo, cuándo se puede empezar y cómo se comprueba que está terminada. Esta skill produce ese texto en Markdown para pegarlo tal cual en la tarjeta.

## Antes de escribir

1. **Localiza el encargo.** Casi toda tarea sale de una spec de `specs/`. Léela entera, sobre todo «Qué construir», «Restricciones» y «Criterios de aceptación». Si lo que piden no tiene spec, puedes redactar la tarjeta igualmente, pero dilo en tu respuesta y añade al DoR «Spec escrita en `specs/…`».
2. **Lee el contexto.** El estado del `README.md`, y los ADRs de `decisions/` que apliquen (fíltralos por su frontmatter). Las restricciones de los ADRs suelen convertirse en puntos del DoD.
3. **Mira el código.** Comprueba en `src/` y `tests/` qué existe ya: funciones, módulos, tests. La «Descripción» tiene que contar el punto de partida real («hoy la app ya deja editar una tabla, pero…»), y el DoR tiene que nombrar dependencias que de verdad faltan o que de verdad están.
4. **Decide el tamaño.** Una tarjeta debe caber en pocas sesiones de una persona. Si la spec tiene varias piezas independientes (por ejemplo, edición y exportación), pártela en tarjetas y di «parte N de `specs/…`» en cada una. Si te piden una sola parte, redacta solo esa, pero nombra las otras en «Fuera de alcance» como «tarjeta aparte».

## Plantilla

Usa exactamente estas secciones, en este orden:

```markdown
## Descripción
<2–4 frases: qué tiene que poder hacer la persona usuaria (o el sistema) al terminar, qué hay hoy y qué falta o está mal.>

## Alcance (parte N de `specs/<spec>.md`)
- <comportamiento concreto y observable>
- <dónde vive la lógica: módulo y función de `src/`>

**Fuera de alcance:** <lo que queda para otras tarjetas o fuera del proyecto>.

## DoR
- [ ] <dependencia: otra spec hecha, función que debe existir, esquema revisado…>
- [ ] Acordado con quien esté tocando `<fichero compartido>` para no pisarse.
- [ ] `specs/<spec>.md` revisada <contra lo que haya cambiado>.

## DoD
- [ ] <criterio verificable con un test, sin red>
- [ ] <criterio verificable…>
- [ ] <prueba manual, si no se puede automatizar, anotada en la PR>
- [ ] `README.md` actualizado.
- [ ] `python -m pytest`, `ruff check .` y `ruff format --check .` en verde.
```

Ponle además un título corto (verbo en infinitivo + objeto, p. ej. «Editar y validar entidades en la app») y dalo fuera del bloque, porque en el tablón va en otro campo.

## Cómo rellenar cada sección

**Descripción.** Escribe desde lo que gana quien usa la herramienta, y luego el hueco técnico. Sin repetir la spec: es el resumen que alguien lee en diez segundos.

**Alcance.** Frases cortas y comprobables. Si la spec nombra funciones, módulos o ficheros, cópialos tal cual: quien coja la tarjeta los buscará por ese nombre. Incluye siempre dónde vive la lógica, porque el proyecto exige que el código reutilizable esté en `src/` y que `src/app.py` y los notebooks solo llamen a funciones.

**DoR (Definition of Ready).** Lo que tiene que ser cierto para *empezar* sin bloquearse. Típicamente:
- specs o funciones de las que depende (comprobadas en el repo);
- datos o esquemas que deben estar revisados;
- coordinación con quien toque los mismos ficheros (`src/app.py` es el sitio habitual de choques);
- la spec revisada (se puede usar la skill `revisar-especificacion`).

Deja todas las casillas sin marcar: las marca el equipo en el tablón. En tu respuesta, fuera del bloque, di qué puntos has comprobado ya en el repo y cuáles no.

**DoD (Definition of Done).** Lo que tiene que ser cierto para darla por *terminada*. Cada punto se comprueba con un test, un comando, un fichero que existe o una prueba manual anotada; «funciona bien» no vale. Sácalos de los «Criterios de aceptación» de la spec y de sus restricciones, y no inventes requisitos nuevos: si crees que falta alguno, propónlo fuera del bloque. Cierra siempre con:
- los tests no llaman a Groq (sin red);
- si aplica, que `src/app.py` no contiene lógica de conversión, validación ni exportación;
- `README.md` actualizado;
- `python -m pytest`, `ruff check .` y `ruff format --check .` en verde (el `AGENTS.md` no da por terminada una tarea con ruff en rojo).

## Estilo

Castellano, como toda la documentación del repo. Frases cortas, sin relleno ni emojis. Nombres de ficheros, funciones y comandos entre comillas invertidas. Lenguaje inclusivo neutro («la persona usuaria», «quien esté tocando…»).

## Qué devolver

1. El título propuesto.
2. La tarjeta en un único bloque ```` ```markdown ```` para copiarla de una vez.
3. Debajo, en dos o tres líneas: qué has comprobado en el repo, qué suposiciones has hecho y qué propondrías añadir o partir.

Si piden varias tarjetas, repite esto para cada una. No escribas ficheros en el repo salvo que lo pidan.

## Ejemplo

Encargo: «Haz la tarea de la parte de edición de `specs/edicion-exportacion.md`».

Título: **Editar y validar entidades en la app**

```markdown
## Descripción
La persona usuaria debe poder corregir en la app las entidades que ha extraído el modelo y marcar el resultado como revisado. Hoy la app ya deja editar una tabla, pero la conversión está dentro de `src/app.py`, no se vuelve a validar contra el esquema y no queda constancia de que alguien lo haya revisado.

## Alcance (parte 1 de `specs/edicion-exportacion.md`)
- Las tablas de resultados de la pestaña «Documento» son editables. En las tablas de listas se pueden añadir y borrar filas. La columna con el nombre del campo no se edita.
- Tras cada cambio, la app reconstruye el JSON y lo valida contra el esquema de su tipo. Los errores se muestran junto a las tablas.
- Un botón «Marcar como validado» está activo solo si el JSON editado es válido. Cualquier edición posterior lo deja otra vez como no validado.
- La conversión de tablas a JSON vive en `src/procesamiento_documental/tablas.py` (`tables_to_entities`), no en la app.

**Fuera de alcance:** exportación a JSON, CSV y Excel (tarjeta aparte), preguntas sobre el documento.

## DoR
- [ ] Los esquemas revisados de los dos tipos de documento están en `main`.
- [ ] `specs/prototipo-streamlit.md` está hecha: existe `entities_to_tables()` y la app muestra las tablas y el resultado de la validación.
- [ ] Acordado con quien esté tocando `src/app.py` para no pisarse.
- [ ] `specs/edicion-exportacion.md` revisada contra los esquemas nuevos.

## DoD
- [ ] `tables_to_entities(tipo, entities_to_tables(x)) == x` para una factura y un informe de alta de ejemplo (test sin red).
- [ ] Una celda vacía vuelve como `null`, una lista sin filas vuelve como `null` y un número escrito como texto vuelve como número (tests).
- [ ] Un valor que no se puede convertir hace fallar la validación con un error que nombra su campo (test).
- [ ] Los códigos (`cpt`, `npi`) conservan los ceros a la izquierda.
- [ ] Editar un campo no vuelve a llamar a Groq.
- [ ] El botón «Marcar como validado» solo se activa con un JSON válido, y editar después lo desmarca (prueba manual anotada en la PR).
- [ ] `src/app.py` no contiene lógica de conversión ni de validación.
- [ ] `README.md` actualizado.
- [ ] `python -m pytest`, `ruff check .` y `ruff format --check .` en verde.
```

Comprobado: `entities_to_tables()` existe en `tablas.py`; `tables_to_entities` todavía no. Sin comprobar: la coordinación sobre `src/app.py` y la revisión de la spec.
