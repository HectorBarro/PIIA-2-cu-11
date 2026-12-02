# Guion de apoyo de la presentación final (CU-11)

Material de consulta para preparar la exposición y las preguntas del tribunal. No es un texto para leer en voz alta. La presentación está en Canva, con el título «CU-11 · Presentación final». Las notas del presentador de cada diapositiva resumen el bloque, el tiempo y las ideas clave de este documento.

Leyenda:

- **[Imprescindible]**: hay que decirlo siempre.
- **[Opcional]**: solo si vais bien de tiempo o si sale en las preguntas.
- **[PENDIENTE]**: falta un dato o una tarea; está en la lista del final.

Todas las cifras salen del repositorio. La fuente principal es `README.md` («Tecnologías» y «Prueba del modelo y evaluación de métricas»), y el detalle por documento está en `output/metricas_20261126-190122-353847.csv` y `output/prueba_modelo_20261126-1901.csv`.

## Datos de la exposición

Fuente: los documentos de `docs/Presentación/`.

- **Cuándo y dónde:** 11-12-2026 a las 11:00, turno 8, en el Salón de Actos de la ETSE. Hay que estar 15 min antes.
- **Duración:** 10 min de exposición, con la demo incluida. Avisan a los 10 min y cortan a los 15. Pasarse penaliza en el criterio de «claridad». Después hay 5 min de preguntas.
- **Medios:** se proyecta desde el portátil de la ETSE. La demo en directo se hace por Teams desde nuestro portátil. Se recomienda enviar también un vídeo de la demo.
- **Entrega:** por la tarea de la Entrega 3 del Campus Virtual, antes del 10-12-2026 a las 23:59. Vale un PDF o una URL que se abra sin iniciar sesión.
- **Evaluación:** 5 criterios con el mismo peso, puntuados de 0 a 5. La defensa vale el 20 % de la nota de la materia.

| Criterio de la rúbrica | Dónde se juega |
|---|---|
| 1. Contextualización y motivación | Diapositivas 2 y 3 |
| 2. Justificación de la solución | Diapositivas 4, 5 y 6 |
| 3. Análisis y demostración del resultado | Diapositivas 7 (u 8), 9 y 10 |
| 4. Respuestas al tribunal | Turno de preguntas (este documento) |
| 5. Claridad | Toda la exposición: tiempo, soporte visual y relevos |

Consejos del profesor (`consejos.txt`), resumidos:

- Ajustarse al tiempo.
- Usar un soporte visual con poco texto.
- Empezar por el «para qué»: no vale decir que nos lo mandaron.
- Explicar las decisiones relevantes sin entrar en mucho detalle técnico.
- Terminar con la demo o los resultados, destacando lo positivo.
- El trabajo futuro, muy acotado.
- Responder con calma: el tribunal no pregunta para pillar.

## Reparto y tiempos

Los bloques A, B y C no llevan nombres: repartidlos entre los tres.

| # | Diapositiva | Bloque | Tiempo | Acumulado |
|---|---|---|---|---|
| 1 | Del documento al dato validado | A | 0:15 | 0:15 |
| 2 | Copiar datos a mano no escala | A | 0:55 | 1:10 |
| 3 | Qué hace la herramienta | A | 0:40 | 1:50 |
| 4 | Cómo está construida | B | 0:50 | 2:40 |
| 5 | Decisión 1: el esquema es el contrato | B | 0:50 | 3:30 |
| 6 | Decisión 2: la persona tiene la última palabra | C | 0:50 | 4:20 |
| 7 | Demo en directo | C | 2:30 | 6:50 |
| 8 | Demo en vídeo (solo si falla la 7) | C | ocupa el tiempo de la 7 | — |
| 9 | Resultados | B | 1:10 | 8:00 |
| 10 | Limitaciones y siguiente paso | A | 0:40 | 8:40 |
| 11 | Conclusión | A | 0:30 | 9:10 |
| 12 | Gracias · ¿Preguntas? | Todos | — | — |

- **Tiempo por bloque:** A 3:00, B 2:50, C 3:20. Quedan 50 s de margen hasta los 10 min.
- **Relevos:** de A a B tras la 3, de B a C tras la 5, de C a B tras la demo y de B a A tras la 9. Basta una frase corta, del tipo «ahora os explicamos cómo está construida».
- **Si vais justos:** recortad primero los puntos [Opcional] y dejad la demo en 2:00 saltando el fallo simulado.

---

## Diapositiva 1 · Del documento al dato validado

- **Bloque y tiempo:** A · 0:15
- **Idea clave:** quiénes somos y qué caso presentamos.
- **Objetivo:** arrancar sin perder tiempo; la motivación va en la siguiente.

**Qué decir**

- [Imprescindible] Los nombres del equipo y el caso: CU-11, propuesto por SDG Group.
- [Imprescindible] Una frase de resumen: «Convertimos imágenes de documentos médicos con ruido en datos estructurados que una persona revisa y valida».

**Pendiente en la diapositiva:** los logos de la USC y de SDG solo tienen marcadores [PENDIENTE P7].

---

## Diapositiva 2 · Copiar datos a mano no escala

- **Bloque y tiempo:** A · 0:55
- **Idea clave:** hoy hay personas que copian a mano los datos de facturas e informes de alta. Queremos saber cuánto de ese trabajo puede hacer un modelo multimodal general sin entrenarlo.
- **Objetivo:** criterio 1. Qué problema hay, por qué importa y a quién afecta, de forma que se entienda sin conocimientos previos.

**Qué decir**

- [Imprescindible] El problema: el personal administrativo lee, clasifica y transcribe a mano facturas médicas e informes de alta. Es lento, caro y propenso a errores.
- [Imprescindible] La pregunta del proyecto, tal como está en la diapositiva: ¿cuánto acierta un modelo multimodal general, sin entrenarlo, con documentos con ruido real? ¿Y cuánto trabajo deja a la persona?
- [Imprescindible] Señalar la captura: marcas de agua, brillos y sombras. Eso es lo que hace difícil el caso.

**Explicación no técnica:** para el ordenador, una factura escaneada es solo una imagen: no sabe dónde está el nombre del paciente ni cuál es el total. Hoy lo lee una persona y lo teclea. Queremos que la máquina haga la primera lectura y que la persona solo revise.

**Explicación técnica:** un modelo multimodal recibe imagen y texto. Aquí lo usamos como lector y estructurador: devuelve un JSON con unos campos fijos por tipo de documento. No hay ajuste fino: solo prompts y un esquema por tipo.

**Datos y ejemplos**

- El dataset trae ruido real: marcas de agua, brillos y sombras (`README.md`, «Datos»).
- [PENDIENTE P5] No hemos medido cuánto tiempo ahorra frente a hacerlo a mano. No deis cifras de ahorro.
- Pendiente en la diapositiva: falta la captura de una factura con ruido [PENDIENTE P2b].

**Preguntas probables**

- **«¿Por qué no un OCR clásico con reglas?»** No lo hemos comparado, así que no afirmamos que sea mejor. Lo que sí podemos decir es que el modelo lee y estructura en un solo paso y no necesita una plantilla para cada formato de documento. El OCR lo usamos aparte, en local (RapidOCR), solo para señalar en la imagen dónde está cada dato.
- **«¿Cuánto tiempo ahorra?»** No lo hemos medido [P5]. Lo que sí medimos es la calidad: el 98,8 % de los campos son correctos, así que la persona pasa de teclear a revisar.
- **«¿Por qué no entrenar un modelo propio?»** El enfoque fue usar un modelo general por API, con Groq, que es lo que indicó SDG. Entrenar exige datos etiquetados y una GPU que no teníamos (ADR `modelo-via-api-groq`). En la muestra, el modelo general cumple los objetivos de calidad con revisión humana.

---

## Diapositiva 3 · Qué hace la herramienta

- **Bloque y tiempo:** A · 0:40
- **Idea clave:** cinco pasos de principio a fin, con dos tipos de documento.
- **Objetivo:** criterio 1 y paso a la solución.

**Qué decir**

- [Imprescindible] Recorrer los 5 pasos:
  1. Cargar la imagen.
  2. Clasificarla: factura o informe de alta.
  3. Extraer los datos a JSON.
  4. Revisar, corregir y validar.
  5. Exportar a JSON, CSV o Excel, y hacer preguntas sobre el documento.
- [Imprescindible] El dataset: 1000 imágenes JPEG en inglés, 500 facturas y 500 informes de alta, todas con ruido. Es el dataset público de Kaggle «Noisy Medical Document Images», elegido de acuerdo con SDG.
- [Opcional] Qué se extrae:
  - **Factura (13 campos evaluables):** hospital, paciente, diagnóstico y código ICD-10, procedimientos con su código CPT y precio, aseguradora y totales.
  - **Informe de alta (9 campos evaluables):** hospital, paciente, diagnóstico, código ICD-10, evolución, procedimientos y medicación.

**Explicación técnica:** el dataset trae la verdad de referencia de cada documento. La limpiamos en `data/processed/` y quitamos los campos que no se ven en la imagen. En las facturas se quitó `medications`. En los informes de alta se quitaron la dirección del hospital, el NPI, el CPT y el precio de cada procedimiento, la aseguradora y los importes (ADR `esquemas-extraccion-documental`).

**Preguntas probables**

- **«¿Por qué un dataset de Kaggle y no documentos reales de SDG?»** Fue una decisión acordada con SDG. No añadáis motivos que no consten. Una ventaja práctica: trae la verdad de referencia, que es lo que permite medir.
- **«¿Los documentos son reales?»** [PENDIENTE P6] El repositorio no dice si son sintéticos o reales anonimizados. Hay que comprobarlo en la ficha de Kaggle antes de la defensa.
- **«¿Funciona con otros idiomas o tipos de documento?»** Solo lo hemos medido con estos dos tipos y en inglés. Un tipo nuevo necesitaría su esquema y su prompt, y habría que volver a medir.

---

## Diapositiva 4 · Cómo está construida

- **Bloque y tiempo:** B · 0:50
- **Idea clave:** la interfaz solo presenta, la lógica está en `src/` y una sola pieza habla con el modelo.
- **Objetivo:** criterio 2, que se vean las piezas.

**Qué decir**

- [Imprescindible] Recorrer el diagrama: persona usuaria → app de Streamlit (solo interfaz) → lógica en `src/` → `cliente.py` → API de Groq con `qwen/qwen3.8-27b`.
- [Imprescindible] «Una sola pieza habla con el modelo»: `cliente.py`. Si cambia el modelo, se toca un único sitio. El modelo y la clave se leen de las variables de entorno `GROQ_MODEL` y `GROQ_API_KEY`.
- [Imprescindible] La evaluación usa la misma tubería que la app: lo que medimos es lo que usa la persona.
- [Opcional] El OCR es local (RapidOCR) y no envía nada fuera.
- [Opcional] No hay base de datos: los resultados y las correcciones viven en la sesión de Streamlit.
- [Opcional] Calidad del código: 227 pruebas sin red en 16 ficheros, 7 ADRs (5 de la solución y 2 de herramientas) y 5 specs terminadas. Ruff es el linter.

**Explicación no técnica:** la pantalla que veis es solo un escaparate. Todo el trabajo lo hacen piezas separadas, y solo una de ellas habla con el servicio de IA. Así se puede probar cada pieza por separado y medir exactamente lo mismo que usa la aplicación.

**Explicación técnica**

- Cada documento lleva dos llamadas con imagen: una de clasificación y otra de extracción. Las dos usan `temperature=0` y `response_format={"type": "json_object"}`.
- Ante un 429 (límite de uso), un fallo de conexión o un 5xx, el cliente reintenta hasta 5 veces por llamada y respeta `retry-after`. El SDK va con `max_retries=0` para que la latencia se mida bien.
- Módulos de `src/procesamiento_documental/`: `ingesta`, `prompts`, `cliente`, `validacion`, `pipeline`, `revision`, `tablas`, `exportacion`, `integraciones`, `localizacion` (OCR), `mensajes`, `metricas` y `demo_errores`.

**Preguntas probables**

- **«¿Por qué Groq?»** Lo indicó SDG. No necesita GPU propia y ofrece modelos con visión y salida JSON. `qwen/qwen3.8-27b` es el único modelo de Groq que acepta imágenes y modo JSON, así que no había otro entre el que elegir (ADR `modelo-via-api-groq`).
- **«¿Y si Groq retira el modelo?»** Puede pasar, porque está en *preview*. Por eso el nombre se lee de `GROQ_MODEL`: cambiarlo no toca el código, aunque habría que volver a medir. Cambiar de proveedor sí obligaría a rehacer el cliente y los mensajes de error.
- **«¿Por qué Streamlit?»** Lo propuso SDG. Permite hacer la demo en Python sin un frontend aparte y ya trae tablas editables, subida de ficheros, descargas y estado de sesión. Gradio se descartó porque las pestañas y el estado por documento habría que montarlos a mano (ADR `interfaz-streamlit`).
- **«¿Por qué `temperature` 0?»** Para que las respuestas sean lo más reproducibles posible al medir. Tiene una consecuencia: repetir la misma petición daría lo mismo, y por eso, al pedir una corrección, se envían los errores (ver la diapositiva 5).

---

## Diapositiva 5 · Decisión 1: el esquema es el contrato

- **Bloque y tiempo:** B · 0:50
- **Idea clave:** no confiamos en que el modelo ni Groq cumplan el formato. Lo validamos nosotros y, si falla, el modelo lo corrige a partir de los errores concretos.
- **Objetivo:** criterio 2, una decisión con argumentos y datos.

**Qué decir**

- [Imprescindible] Hay un esquema JSON por tipo, solo con lo que se ve en la imagen. Es el contrato: las tablas, la exportación y la evaluación dependen de que la respuesta tenga exactamente esas claves.
- [Imprescindible] El problema: el modo estricto de Groq (`json_schema`) no se aplicaba con imágenes. El 19-11, Groq rechazó con un 400 `json_validate_failed` 11 de 22 extracciones y 2 de 24 clasificaciones: se perdía la mitad.
- [Imprescindible] La solución tiene tres pasos:
  1. Pedir solo un objeto JSON.
  2. Validarlo en `cliente.py` con `jsonschema`.
  3. Si no cumple el esquema, devolver al modelo su respuesta con la lista de errores, con un máximo de 3 llamadas.
- [Imprescindible] El código nunca arregla el JSON: si el modelo no lo corrige, el fallo queda a la vista.
- [Imprescindible] La cifra: los JSON válidos pasan del 46 % (19-11, modo estricto) al 95,8 % (26-11, prompts v1.2).
- [Opcional] Anécdota: una de las clasificaciones rechazadas traía un `document_type` fuera del `enum`. Eso sería imposible si Groq aplicara de verdad el modo estricto, y así supimos que solo validaba al final.

**Explicación no técnica:** le damos al modelo un formulario con casillas fijas. Antes, el servicio tiraba el formulario entero si una casilla estaba mal. Ahora lo revisamos nosotros y, si algo falla, se lo devolvemos al modelo señalando qué está mal para que lo corrija.

**Matices (para las preguntas)**

- **Las mediciones no son idénticas.** El CSV de la ejecución del 19-11 a las 12:24 no registra la versión exacta de los prompts; solo consta que es anterior a la 1.2. El cambio principal entre esa ejecución y la del 26-11 es el modo de pedir la respuesta. Por eso las notas dicen que la mejora «suma el cambio de modo y los prompts v1.2».
- **Deducción nuestra, sin verificar.** En la medición del 26-11 parece que no hizo falta ninguna corrección de formato:
  - Los tokens de entrada son idénticos dentro de cada tipo: 4366 en todas las facturas y 4302 en todos los informes de alta. Eso es lo que cuestan 2 llamadas con imagen, y una corrección los habría aumentado.
  - Los 4 o 5 intentos que registra el CSV serían reintentos por el límite de uso (429), porque `attempts` cuenta todas las llamadas.
  - Si es así, el bucle de corrección fue una red de seguridad que ese día no se usó. Lo que evitó las pérdidas fue dejar de pedir `json_schema`.

**Preguntas probables**

- **«¿Por qué no arreglar el JSON en el código, por ejemplo rellenando con `null`?»** Ocultaría los errores del modelo, y la evaluación contaría como «leído y ausente» un campo que el modelo ni siquiera devolvió. El modelo se corrige o falla a la vista (ADR `validacion-esquema-en-cliente`).
- **«¿Por qué 3 llamadas y no más?»** Cada corrección reenvía la conversación y gasta cuota, que es el recurso escaso: 200 000 tokens al día. Si con 3 no basta, la respuesta se marca como inválida y cuenta como fallo.
- **«¿Por qué no reintentar sin más?»** Con `temperature` 0 saldría la misma respuesta. Los errores cambian el prompt.
- **«¿Qué pasa si tras 3 llamadas sigue mal?»** Si el JSON no cumple el esquema, se devuelve y se marca como inválido. Si Groq lo rechazó, la app muestra un aviso en castellano (escenario `json-invalido` del modo demostración).
- **«¿Un JSON válido es un JSON correcto?»** No. «Válido» quiere decir que cumple el formato. Que los valores sean correctos se mide aparte, frente a la verdad de referencia: 252 de 255 campos (diapositiva 9).

---

## Diapositiva 6 · Decisión 2: la persona tiene la última palabra

- **Bloque y tiempo:** C · 0:50
- **Idea clave:** el modelo propone y la persona corrige y valida. Además, el chat no puede inventar un dato.
- **Objetivo:** criterio 2.

**Qué decir**

- [Imprescindible] **Corregir y validar.** Los datos se corrigen en tablas editables. «Marcar como validado» solo se activa si el JSON editado es válido, y cualquier edición posterior lo deja otra vez sin validar.
- [Imprescindible] **Preguntar sin inventar.** El modelo traduce la pregunta a rutas del JSON, como `financials.total_charges`, y el código lee el valor. Todo valor que se muestra existe en el JSON.
- [Imprescindible] **Avisar de las correcciones.** Si la respuesta usa un dato que corrigió una persona, lo dice y muestra el valor que había extraído el modelo.
- [Opcional] **Señalar el dato.** El OCR local dibuja la caja solo si encuentra el texto con una confianza de al menos 0,5. Si no, dice que no lo ha localizado: nunca dibuja una caja estimada.
- [Opcional] Los errores se explican en castellano, con el detalle técnico plegado aparte.

**Explicación no técnica:** el chat no responde «de memoria». Busca el dato en la ficha que la persona ya ha revisado y lo copia tal cual. Si una persona cambió ese dato, la respuesta lo dice.

**Explicación técnica**

- El chat envía a Groq el JSON, la pregunta y los 10 últimos mensajes, sin la imagen. Groq devuelve una acción (`lookup`, `clarify` u `out_of_scope`) y las rutas, nunca los valores.
- El chat usa el último JSON validado o, si no hay ninguno, el del modelo. `revision.entity_changes()` calcula qué cambió la persona, y esos cambios no viajan a Groq.
- El «campo adicional», para pedir un dato que no está en el esquema, sí reenvía la imagen. El dato se guarda aparte, en `additional_fields`.
- El prompt trata los valores del JSON y el historial como datos, nunca como instrucciones, para protegerse de la inyección de prompts (OWASP LLM01).

**Preguntas probables**

- **«¿Por qué no mandar la imagen con cada pregunta (Visual QA)?»** Hay tres motivos (ADR `consulta-por-rutas-json`):
  - Podría responder con un valor distinto del de la tabla.
  - Ignoraría las correcciones de la persona.
  - Cada pregunta gastaría los tokens de una imagen, unos 4400 por factura entre las dos llamadas.
- **«¿Puede hacer cálculos, como sumas o diferencias?»** No, a propósito: solo recupera valores explícitos. Si la pregunta es ambigua o falta el dato, pide una aclaración. Si no trata del documento, la rechaza.
- **«Si solo busca en un JSON, ¿para qué hace falta el modelo?»** Las preguntas llegan en castellano y con sinónimos («¿de cuánto es la factura?»), y las claves están en inglés (`financials.total_charges`). Traducir la pregunta a una ruta es justo lo que el modelo hace bien.
- **«¿Y si el OCR no encuentra el dato?»** Lo dice. Preferimos no señalar nada a señalar mal.

---

## Diapositiva 7 · Demo en directo

- **Bloque y tiempo:** C · 2:30
- **Idea clave:** la herramienta funciona de principio a fin con un documento del dataset.
- **Objetivo:** criterio 3, la demostración.

**Qué decir**

- [Imprescindible] Mientras procesa, contad lo que está pasando: clasifica, extrae, valida y el OCR lee la imagen.
- [Imprescindible] Si algo se atasca más de 20 s o salta un 429, pasad a la diapositiva 8.

El recorrido paso a paso y el plan de contingencia están en «Guion de la demo», más abajo.

---

## Diapositiva 8 · Demo en vídeo (respaldo)

- **Bloque y tiempo:** C · ocupa el tiempo de la 7.
- **Cuándo usarla:** solo si falla la demo en directo. Si la demo ha ido bien, saltadla.
- **Qué decir:** narrad el vídeo con los mismos puntos de la demo.
- **Pendiente:** grabar el vídeo e insertarlo [PENDIENTE P2b].

---

## Diapositiva 9 · Resultados

- **Bloque y tiempo:** B · 1:10
- **Idea clave:** se cumplen los 4 objetivos de calidad y, además, el 98,8 % de los campos son correctos.
- **Objetivo:** criterio 3, con evidencia concreta y análisis de calidad.

**Qué decir**

- [Imprescindible] Cómo se midió: el 26-11-2026, con 24 documentos (12 facturas y 12 informes de alta, semilla 42), los prompts v1.2 y `temperature` 0. Se usó `script/evaluar_metricas.py`, que es la misma tubería que la app.
- [Imprescindible] Los 4 objetivos de `specs/evaluacion-metricas.md`:

  | Objetivo | Umbral | Resultado |
  |---|---|---|
  | Clasificación | ≥ 95 % | 95,8 % |
  | JSON válidos | ≥ 90 % | 95,8 % |
  | Latencia p95 | ≤ 10 s | 2,78 s |
  | Coste por 1000 imágenes | ≤ 10 USD | 4,66 USD |

- [Imprescindible] La calidad de los datos: 252 de 255 campos correctos (98,8 %), ningún campo ausente y 20 de 23 documentos perfectos.
- [Imprescindible] Los 3 fallos son de lectura; ninguno es de formato:
  1. **Factura 100072:** leyó la dirección del hospital como «Ila Scudder Road» en lugar de «Ida Scudder Road». Falla una letra.
  2. **Factura 100347:** leyó un código CPT como «0360» en lugar de «0260». Falla un dígito, y como la lista se compara entera, falla todo el campo `procedures`.
  3. **Informe de alta 200017:** la lista de procedimientos quedó incompleta. Faltó «Comprehensive Metabolic Panel (CMP)», recortó dos nombres y la normalización partió «Office Visit, Est» por la coma.
- [Opcional] Evolución de los JSON válidos: 54 % (11-11, v1.0) → 46 % (19-11, modo estricto) → 95,8 % (26-11, v1.2).

**Matices: decidlos si preguntan, sin esconderlos**

- **Clasificación (95,8 %).** El documento 24, el informe de alta 200014, no llegó al modelo por un 429: la cuota diaria ya estaba casi gastada (el error dice que se habían usado 199 553 de los 200 000 tokens). Entre los 23 documentos clasificados, acertó los 23.
- **JSON válidos (95,8 %).** Ese mismo documento cuenta como fallo.
- **Latencia.** Es la suma de clasificación y extracción por imagen, con una media de 2,39 s. Los unos 46 s por documento que aparecen en el CSV de métricas son esperas por el límite de uso, no latencia del modelo.
- **Coste.** La ejecución se hizo sin precios, así que se calculó después:
  - Datos: 99 714 tokens de entrada y 7 996 de salida, a 0,80 y 4,00 USD por millón.
  - Resultado: 0,112 USD la muestra, y 0,112 / 24 × 1000 = 4,66 USD.
  - Es una cota inferior, porque la llamada que recibió el 429 no informa de sus tokens.
  - Dividiendo entre los 23 documentos procesados saldrían unos 4,86 USD, que también está por debajo de 10.
- **Las tres ejecuciones no son del todo comparables.** Cambian la muestra (40 documentos frente a 24) y la versión de los esquemas y los prompts. El paso del 54 % al 46 % no significa que el modelo empeorara: la del 11-11 usaba esquemas anteriores a su revisión, y la del 19-11 dejó a la vista el problema del modo estricto.

**Preguntas probables**

- **«¿24 documentos es una muestra representativa?»** Es pequeña, el 2,4 % del dataset, y lo decimos en las limitaciones. Es fija (semilla 42) y equilibrada (12 + 12). La limita la cuota: una ejecución de 24 documentos gasta unos 108 000 de los 200 000 tokens diarios. El siguiente paso es repetirla en varios días para ampliar la muestra.
- **«¿Por qué fallan esos campos?»** Por la lectura de caracteres en imágenes con ruido (una letra, un dígito) y por las listas largas. Por eso hace falta la revisión humana.
- **«¿Habéis medido precisión y exhaustividad (*recall*)?»** Medimos el acierto por campo y por documento frente a la verdad de referencia limpia. La comparación ignora mayúsculas y espacios, y las listas se comparan completas y en orden. No hemos calculado precisión ni exhaustividad por campo.
- **«¿Qué significa p95?»** Que el 95 % de las imágenes tardó 2,78 s o menos.

---

## Diapositiva 10 · Limitaciones y siguiente paso

- **Bloque y tiempo:** A · 0:40
- **Idea clave:** contar lo que no funciona o no sabemos antes de que nos lo pregunten.
- **Objetivo:** criterio 3, con limitaciones honestas y un trabajo futuro acotado.

**Qué decir**

- [Imprescindible] La muestra es de 24 documentos, limitada por la cuota diaria de Groq (200 000 tokens).
- [Imprescindible] 1 de cada 8 documentos trae algún dato mal (3 de 23). La revisión humana forma parte del diseño, no es un añadido.
- [Imprescindible] El modelo está en *preview* y es una API externa, así que las imágenes salen del equipo. Con datos médicos reales habría que revisar antes la protección de datos.
- [Opcional] Solo cubre 2 tipos de documento, en inglés.
- [Imprescindible] El siguiente paso, acotado: medir con más documentos y pasar a inferencia local para no enviar datos fuera.

**Preguntas probables**

- **«¿Por qué no habéis hecho ya la inferencia local?»** Requiere una GPU que no tenemos. La planificación con SDG la dejaba como ampliación: vLLM con un modelo abierto, sin tocar la interfaz (ADR `modelo-via-api-groq` y `docs/Planificación.pdf`).
- **«¿Cumple el RGPD?»** No lo hemos evaluado; hemos trabajado con un dataset público. Con documentos reales habría que revisarlo antes de enviar ninguna imagen fuera, y por eso proponemos la inferencia local.

---

## Diapositiva 11 · Conclusión

- **Bloque y tiempo:** A · 0:30
- **Idea clave:** tres ideas, en positivo.
- **Objetivo:** cerrar con lo que se ha conseguido.

**Qué decir**

- [Imprescindible] **Sin entrenar nada:** el 98,8 % de los campos son correctos en la muestra de 24 documentos.
- [Imprescindible] **Fiabilidad por diseño:** un esquema validado, valores que el modelo no puede inventar y una persona que valida.
- [Imprescindible] **Usable de principio a fin:** cargar, corregir, preguntar y exportar en la misma aplicación.
- [Imprescindible] Cerrar y dar paso a las preguntas.

---

## Diapositiva 12 · Gracias · ¿Preguntas?

- Se queda fija durante los 5 min de preguntas.
- Responde quien hizo esa parte.
- Si nadie sabe algo, decidlo y explicad cómo se comprobaría.

---

## Guion de la demo

### Preparación

- [ ] Ensayar la demo completa con cronómetro al menos dos veces, con el documento elegido.
- [ ] **Documento propuesto:** la factura `med_doc_bill_100072_noisy.jpg`. En la medición del 26-11, el modelo leyó «Ila Scudder Road» donde pone «Ida Scudder Road», así que es un error real que se puede corregir en directo. [PENDIENTE: comprobar en el ensayo que el error se repite. No está garantizado que el modelo responda igual. Si no se repite, corregid otro campo y presentadlo como ejemplo.]
- [ ] Comprobar el `.env`, con `GROQ_API_KEY` y `GROQ_MODEL`.
- [ ] Arrancar la app en modo demostración, para tener también la pestaña de fallos:

  ```powershell
  $env:DEMO_ERRORES = "1"
  .\.venv\Scripts\python.exe -m streamlit run src/app.py
  ```

  En este modo, la URL sin `?fallo=` es la app normal, que llama a Groq de verdad.
- [ ] Dejar abiertas dos pestañas:
  - `http://localhost:8501/`, con la factura elegida ya seleccionada.
  - `http://localhost:8501/?fallo=cuota`, para el fallo simulado. Es opcional.
- [ ] **Cuota:** no ejecutar `script/evaluar_metricas.py` el día de la defensa. Una ejecución gasta unos 108 000 tokens, y el límite es de 200 000 al día.
- [ ] Probar en Teams que se comparte la pantalla de nuestro portátil, con el zoom del navegador alto para que se lea al proyectar.
- [ ] Grabar el vídeo de respaldo e insertarlo en la diapositiva 8 [PENDIENTE P2b].

### Recorrido (2:30)

| Tiempo | Acción | Qué decir |
|---|---|---|
| 0:00–0:15 | En la pestaña «Documento», con la factura elegida, pulsar «Procesar documento». | «Clasifica y extrae con dos llamadas al modelo; mientras, el OCR local lee la imagen». |
| 0:15–0:45 | Enseñar el tipo predicho, que el JSON es válido y las tablas. Comparar la dirección del hospital con la imagen. | «Aquí ha leído *Ila*; en la imagen pone *Ida*». |
| 0:45–1:05 | Corregir el valor en la tabla `campos` y pulsar «Marcar como validado». | «La persona tiene la última palabra. El botón solo se activa si el JSON es válido». |
| 1:05–1:45 | Ir a la pestaña «Consulta al documento». Preguntar «¿Cuál es la dirección del hospital?» y después «¿Cuál es el total de cargos?». | «Responde con el dato validado y avisa de que lo corrigió una persona, con el valor original. En la segunda, la caja señala en la imagen dónde está el dato». |
| 1:45–2:10 | Volver a «Documento» y descargar el Excel. | «Se exporta lo que ha revisado la persona, no la respuesta original del modelo». |
| 2:10–2:30 | [Opcional] En la pestaña `?fallo=cuota`, pulsar «Procesar documento». | «Si Groq agota la cuota, la app lo explica en castellano y dice qué hacer». |

[PENDIENTE: comprobar en el ensayo que «¿Cuál es el total de cargos?» responde con `financials.total_charges` y dibuja la caja.] Para un campo corregido, el OCR busca primero el valor original del modelo; como «Ila» no aparece en la imagen, es posible que la dirección salga como «no localizada». Por eso la caja se enseña con la pregunta del total.

### Plan de contingencia

- **«Procesar documento» tarda más de 20 s o sale el aviso de cuota (429):** decid «esto es justo el límite de uso de Groq del que hablábamos» y pasad a la diapositiva 8.
- **Falla Teams:** como mucho, un intento de reconexión. Después, a la diapositiva 8.
- **El modelo no repite el error de lectura:** corregid cualquier otro campo y explicadlo como ejemplo.
- **El chat pide una aclaración:** es el comportamiento previsto. Leedla en voz alta y elegid la opción; de paso, enseña esa función.
- **La demo se alarga:** saltad el paso opcional y acortad la exportación.

---

## Glosario

| Término | Significado |
|---|---|
| ADR | Registro de una decisión de arquitectura, con su motivación y sus alternativas. Están en `decisions/`. |
| API | Interfaz para usar un servicio desde el código; aquí, la de Groq. |
| Clasificación | Decidir si la imagen es una factura (`bill`) o un informe de alta (`discharge_summary`). |
| Cuota y error 429 | Límite de uso de Groq: 200 000 tokens al día en el nivel `on_demand`. El 429 es el código HTTP de «demasiadas peticiones». |
| CPT | Código de procedimiento médico de EE. UU. que aparece en las facturas. |
| Esquema JSON | Definición de las claves y los tipos que debe tener la respuesta. Hay uno por tipo de documento. |
| Evidencia | Dato del JSON en el que se apoya una respuesta del chat, con su ruta. |
| Extracción | Pasar los datos de la imagen a un JSON que cumple el esquema de su tipo. |
| Groq | Proveedor de inferencia en la nube, indicado por SDG. |
| ICD-10 (CIE-10) | Código de diagnóstico. |
| JSON | Formato de texto estructurado en pares clave-valor. |
| `json_object` y `json_schema` | Dos modos de salida de Groq. El primero solo garantiza un objeto JSON. El segundo debería ajustarse al esquema, pero con imágenes no lo aplicaba. |
| `json_validate_failed` (400) | Rechazo de Groq cuando la salida no cumple lo pedido. |
| Latencia p95 | Tiempo por debajo del cual queda el 95 % de las imágenes. |
| Modelo multimodal | Modelo que recibe imagen y texto. |
| MRN | Número de historia clínica del paciente. |
| NPI | Identificador del proveedor sanitario en EE. UU. |
| OCR | Reconocimiento óptico de caracteres. Aquí es RapidOCR, en local, y solo sirve para localizar datos en la imagen. |
| *Preview* | Modelo en fase de prueba en Groq, que puede retirarse sin aviso. |
| `PROMPT_VERSION` | Versión de los prompts de clasificación y extracción. La actual es la 1.2. |
| Ruta JSON | Dirección de un dato dentro del JSON, por ejemplo `patient.name` o `procedures[0].cpt`. |
| Spec | Encargo con criterios de aceptación. Están en `specs/`. |
| Streamlit | Librería de Python para hacer aplicaciones web de datos. |
| `temperature` | Grado de aleatoriedad del modelo. Con 0 es lo más determinista posible. |
| Token | Unidad de texto (o de imagen) por la que la API cobra y pone límites. |
| Verdad de referencia | Valores correctos de cada documento, limpios en `data/processed/`, con los que se mide. |
| Visual QA | Preguntar al modelo sobre la imagen. Se rechazó (ADR `consulta-por-rutas-json`). |

## Preguntas frecuentes generales

- **«¿Qué ha aportado cada uno?»** Que responda cada uno de su parte. Según el historial de git, el reparto fue este:
  - Una persona hizo la interfaz, el chat y el OCR.
  - Otra hizo la ingesta, el cliente, la tubería, la edición, la exportación, los mensajes de error y el modo demostración de fallos.
  - La tercera hizo los esquemas, los prompts, la evaluación, la validación en el cliente, los ADRs y la documentación de arquitectura.
- **«¿Cómo habéis trabajado?»**
  - Con specs con criterios de aceptación (5, todas terminadas), ADRs (7), 227 pruebas sin red y Ruff.
  - Con reuniones con SDG el 08-10, el 22-10 y el 06-11, y una planificación de 8 semanas.
- **«¿Habéis usado asistentes de IA?»** Sí. La configuración está en el ADR `configuracion-asistentes`: `AGENTS.md`, más los skills y subagentes que leen tanto Copilot como Claude Code. El uso se describe en `docs/uso-asistentes-ia.pdf` [PENDIENTE: repasar ese PDF antes de la defensa].
- **«¿Qué haríais distinto?»** Esta respuesta es vuestra: no consta en el repositorio. Una idea apoyada en lo medido: medir antes y con más margen de cuota. La cuota cortó la ejecución del 11-11 y la del 19-11 por la tarde, y el 26-11 dejó fuera un documento.
- **«¿Cuánto costaría procesar los 1000 documentos?»** Según la estimación, 4,66 USD, que es una cota inferior.
- **«¿Y si el dato que busco no está en el JSON?»** Para eso está el «campo adicional»: sí envía la imagen y guarda el dato aparte.
- **«¿Qué pasa con un documento que no es ni factura ni informe de alta?»** La app lo avisa en castellano; ese caso tiene su propio mensaje (escenario `no-reconocido` del modo demostración).
- **«¿Y si el documento trae texto que intenta manipular al modelo?»** El prompt del chat trata los valores del JSON y el historial como datos, nunca como instrucciones. No consta que se haya probado con documentos maliciosos.

## Puntos débiles y cómo abordarlos

| Punto débil | Cómo abordarlo |
|---|---|
| La muestra es pequeña (24 documentos). | Reconocerlo y explicar la cuota. La muestra es fija y equilibrada. El siguiente paso es ampliarla en varios días. |
| La clasificación queda justo por encima del umbral (95,8 % frente a 95 %). | El único fallo fue un 429 de cuota, no un error de clasificación: entre los clasificados, 23 de 23. |
| Se usó un dataset de Kaggle en lugar de documentos de SDG (C5). | Fue una decisión acordada con SDG. No inventar motivos. |
| Los casos de la propuesta (validación regulatoria, fraude) no están cubiertos (C6). | El alcance es clasificación, extracción, revisión y consulta. Las reglas de negocio quedaron fuera de forma explícita; el JSON validado es la base sobre la que se aplicarían. |
| Dependencia de Groq y de un modelo en *preview*. | Hay un único punto de contacto (`cliente.py`) y el modelo se lee de una variable de entorno. Cambiar de proveedor obligaría a rehacer el cliente y los mensajes (ADR `modelo-via-api-groq`). |
| Las imágenes se envían a una API externa. | Reconocerlo. La inferencia local es el siguiente paso, y requiere GPU. |
| 1 de cada 8 documentos trae algún error. | La revisión humana forma parte del diseño. Los errores son de lectura y la app permite corregirlos y avisa de lo corregido. |
| La heurística de procedimientos con coma. | `split_procedures` parte los procedimientos por las comas y vuelve a unir cuatro nombres conocidos (`PROCEDURES_WITH_COMMA`). Un nombre nuevo con coma acaba partido, y así está documentado en `pipeline.py`. Afectó al informe 200017. |
| El coste es una cota inferior y se divide entre 24. | Explicar el cálculo. Dividido entre 23, saldrían unos 4,86 USD, también por debajo de 10. |
| El bucle de corrección probablemente no se usó el 26-11 (deducción). | Su valor se vio el 19-11, cuando se perdieron 11 de 22 extracciones. El cambio a `json_object` acabó con los rechazos, y el bucle es la red de seguridad. |
| No hay medida del tiempo que se ahorra (P5). | No inventar cifras. Decir que medimos la calidad, no el tiempo de la persona. |
| El README llama «Visual QA» a la consulta (C2). | Si sale, aclarar que el chat no ve la imagen y que el README usa un nombre antiguo. |

## Contradicciones detectadas (sin resolver)

Las señalo aquí para que no os pillen por sorpresa; ninguna está corregida.

- **C1.** El encargo pedía el guion en `docs/presentacion/`, pero la carpeta real es `docs/Presentación/`. Este guion está en la carpeta real.
- **C2.** `README.md` («Dentro del proyecto») y `docs/Planificación.pdf` llaman a la consulta «Visual QA» o «preguntas sobre la imagen». El ADR `consulta-por-rutas-json` rechaza Visual QA: el chat no envía la imagen; solo la envía el «campo adicional».
- **C3.** El flujo 4 de `ARCHITECTURE.md` lista 3 objetivos de calidad, sin el coste. El README y la spec listan 4. La presentación usa 4.
- **C4.** El ADR `interfaz-streamlit` sitúa la creación de `app.py` en la semana 2, y `docs/Planificación.pdf`, en la semana 3. No afecta a la presentación.
- **C5.** La propuesta CU-11 habla de documentos reales de SDG y de endpoints facilitados. El proyecto usa un dataset público de Kaggle y Groq. Respuesta acordada: fue una decisión con SDG.
- **C6.** La propuesta menciona usos más específicos, como la validación regulatoria o el fraude. El proyecto cubre clasificación y extracción de entidades, y deja las reglas de negocio fuera de forma explícita.

## Supuestos de este guion

- El reparto A/B/C y los tiempos son los del checkpoint. Los nombres los ponéis vosotros.
- El documento de la demo (factura 100072) se propone por su error real en la medición. Hay que comprobar que se repite.
- La deducción de que el 26-11 no hubo correcciones de formato se basa en los tokens y no está verificada en registros.
- Los 4,86 USD por 1000 imágenes son un cálculo propio con los mismos datos del README: 0,1118 USD / 23 × 1000.
- «1 de cada 8» son 3 de 23 documentos (13 %), como dice el README.

## Pendientes

- [ ] **P2b.** Grabar el vídeo de respaldo e insertarlo en la diapositiva 8. Poner la captura de una factura con ruido en la diapositiva 2.
- [ ] **P5.** Decidir si se menciona el ahorro de tiempo. No hay ninguna medida.
- [ ] **P6.** Comprobar en la ficha de Kaggle si las imágenes son sintéticas o reales anonimizadas.
- [ ] **P7.** Poner los logos de la USC y de SDG en la portada, si se pueden usar, o quitar los marcadores.
- [ ] **P8.** Elegir la forma de entrega: un PDF exportado o el enlace de Canva de solo lectura. Si es el enlace, comprobar en una ventana privada que se abre sin sesión. Plazo: 10-12-2026 a las 23:59.
- [ ] Comprobar en el ensayo que la factura 100072 repite el error de lectura.
- [ ] Comprobar que «¿Cuál es el total de cargos?» devuelve el dato y dibuja la caja del OCR.
- [ ] Verificar la deducción sobre las correcciones de formato del 26-11 antes de afirmarla.
- [ ] Repasar `docs/uso-asistentes-ia.pdf`.
- [ ] Hacer un ensayo completo cronometrado, con los relevos, y quedar por debajo de 9:30.
- [ ] El día de la defensa: llegar 15 min antes, con el portátil cargado, Teams probado, el `.env` comprobado y la cuota sin gastar.
