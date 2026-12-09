# Guion de apoyo de la presentación final (CU-11)

Material de consulta para preparar la exposición y las preguntas del tribunal. No es un texto para leer en voz alta: da, para cada diapositiva, la idea clave, qué contar, los datos con su fuente y las preguntas probables. La presentación es `presentacion.pptx`, en esta misma carpeta. Las notas del orador de cada diapositiva llevan su sección de este guion.

Leyenda:

- **[Imprescindible]**: hay que decirlo siempre.
- **[Opcional]**: solo si vais bien de tiempo o si sale en las preguntas.
- **[PENDIENTE Pn]**: falta un dato o una tarea; está en la lista del final.

**Fuentes de las cifras.**

- **Métricas:** son las de la evaluación ampliada, 300 documentos evaluados del 03-12 al 08-12-2026. Salen de `resultados/evaluacion_agregada.csv`, que es lo que imprime `script/agregar_evaluacion.py` y lo que muestra la pestaña «Reporte de métricas». También están en `README.md`, «Tecnologías». Los objetivos están en `specs/evaluacion-metricas.md`, y el reparto en lotes, en `specs/evaluacion-ampliada.md`.
- **Lecturas del modelo en los ejemplos de la diapositiva 10:** el agregado no guarda los valores extraídos, solo los recuentos. Por eso salen de los CSV de `output/` de los 5 lotes de Alejandro (lotes 2, 5, 8, 11 y 14, 100 documentos), que guardan la respuesta del modelo. Las verdades de referencia de esos ejemplos están comprobadas a ojo en las imágenes de `data/raw/`.
- **Funcionamiento:** sale del código de `src/` y de los ADRs de `decisions/`.
- **Mediciones anteriores** (11-11, 19-11 y 26-11): solo se usan como historia, en la diapositiva 5 y en el anexo A2.

## Cómo usar la presentación

- **Abrirla:** `presentacion.pptx` en PowerPoint. Las fuentes, los iconos y las imágenes van dentro del archivo, así que no necesita la carpeta `assets/` ni internet. `assets/` guarda los originales de las imágenes y los recortes.
- **Al exponer:** usad la vista del moderador (Alt+F5), que enseña las notas solo en vuestra pantalla. Las teclas son las de PowerPoint:

  | Tecla | Acción |
  |---|---|
  | →, espacio, AvPág, Intro o clic | Siguiente |
  | ←, RePág | Anterior |
  | número + Intro | Va a esa diapositiva (por ejemplo, 14 + Intro para el vídeo) |
  | Inicio / Fin | Portada / última diapositiva |

- **Vídeo de respaldo:** va en el anexo A0 (diapositiva 14). Todavía hay que grabarlo e insertarlo en esa diapositiva [PENDIENTE P2].
- **PDF:** en PowerPoint, «Archivo > Exportar > Crear PDF». `script/exportar_presentacion.py` era para la versión HTML, que ya no existe, así que no sirve.
- **Qué se entrega y se proyecta:** `presentacion.pdf`, con 18 páginas:
  - Las 13 diapositivas de la exposición.
  - El vídeo de respaldo (A0).
  - 4 anexos para las preguntas (A1 a A4).

  El PDF no reproduce vídeo, así que el vídeo se sube aparte al Campus Virtual.
- **Anexos:** van detrás de «Gracias» y no cuentan en el tiempo. Solo se usan para responder preguntas.

## Datos de la exposición

Fuente: los documentos de `docs/Presentación/`.

- **Cuándo y dónde:** 11-12-2026 a las 11:00, turno 8, en el Salón de Actos de la ETSE. Hay que estar 15 min antes.
- **Duración:** 10 min de exposición, con la demo incluida. Avisan a los 10 min y cortan a los 15, y pasarse penaliza en el criterio de «claridad». Después hay 5 min de preguntas.
- **Medios:** se proyecta desde el portátil de la ETSE. La demo en directo se hace por Teams desde vuestro portátil. Recomiendan enviar también un vídeo de la demo.
- **Entrega:** por la tarea de la Entrega 3 del Campus Virtual, antes del 10-12-2026 a las 23:59. Vale un PDF o una URL que se abra sin iniciar sesión.
- **Evaluación:** 5 criterios con el mismo peso, puntuados de 0 a 5. La defensa vale el 20 % de la nota de la materia.

| Criterio de la rúbrica | Dónde se juega |
|---|---|
| 1. Contextualización y motivación | Diapositivas 2 y 3 |
| 2. Justificación de la solución | Diapositivas 4, 5, 6 y 7 |
| 3. Análisis y demostración del resultado | Diapositivas 8, 9, 10 y 11 |
| 4. Respuestas al tribunal | Turno de preguntas: este documento y los anexos A1 a A4 |
| 5. Claridad | Toda la exposición: tiempo, soporte visual y relevos |

Consejos del profesor (`consejos.txt`), resumidos:

- Ajustarse al tiempo y usar un soporte muy visual, con poco texto.
- Empezar por el «para qué»: no vale decir que nos lo mandaron.
- Explicar las decisiones relevantes sin mucho detalle técnico.
- Terminar con la demo o los resultados, destacando lo positivo.
- El trabajo futuro, muy acotado.
- Responder con calma: el tribunal no pregunta para pillar.

## Reparto y tiempos

El reparto está sacado de la autoría en git y lo decidís vosotros:

- **A (Alejandro):** ingesta, cliente, tubería, edición, exportación y mensajes de error.
- **H (Héctor):** esquemas, prompts, evaluación, validación en el cliente, ADRs y arquitectura.
- **R (Rodrigo):** interfaz, chat, OCR, perfiles y Docker.

| # | Diapositiva | Ponente | Tiempo | Acumulado |
|---|---|---|---|---|
| 1 | Del documento escaneado al dato validado | A | 0:15 | 0:15 |
| 2 | Copiar datos a mano no escala | A | 0:50 | 1:05 |
| 3 | Del documento al dato revisado, en una sola aplicación | A | 0:40 | 1:45 |
| 4 | Una sola pieza habla con el modelo | H | 0:45 | 2:30 |
| 5 | El esquema lo validamos nosotros | H | 0:50 | 3:20 |
| 6 | La persona tiene la última palabra y el chat no inventa | R | 0:45 | 4:05 |
| 7 | No solo facturas: perfiles para otros documentos | R | 0:35 | 4:40 |
| 8 | Demo: una factura del dataset, de principio a fin | R | 2:20 | 7:00 |
| 9 | Cumple los cuatro objetivos de calidad | H | 0:50 | 7:50 |
| 10 | Los 3 fallos son de lectura | H | 0:35 | 8:25 |
| 11 | Lo que todavía no sabemos | A | 0:30 | 8:55 |
| 12 | Un modelo general, fiable por diseño | A | 0:20 | 9:15 |
| 13 | Gracias · ¿Preguntas? | Todos | — | — |

- **Tiempo por ponente:** A 2:35, H 3:00, R 3:40. Quedan 45 s de margen hasta los 10 min.
- **Relevos:** de A a H tras la 3, de H a R tras la 5, de R a H tras la demo y de H a A tras la 10. Basta una frase corta: «Héctor os cuenta cómo está construida».
- **Si vais justos:** recortad primero los puntos [Opcional] y, en la demo, el tramo del perfil (los últimos 30 s).

---

## Diapositiva 1 · Del documento escaneado al dato validado

- **Ponente y tiempo:** A · 0:15
- **Idea clave:** quiénes somos y qué caso presentamos.
- **Objetivo:** arrancar sin perder tiempo; la motivación va en la siguiente.

**Qué decir**

- [Imprescindible] Los nombres del equipo y el caso: CU-11, propuesto por SDG Group.
- [Imprescindible] Una frase de resumen: «Convertimos imágenes de documentos con ruido en datos estructurados que una persona revisa y valida».

**Sobre la ilustración:** el JSON tiene el formato real de la exportación (`document_type`, `validated_by_human` y `entities`, de `exportacion.py`). Los valores son los de la factura 100072 de la demo: la paciente Neha Gupta y un total de 796,00 USD. No es una captura de la app.

---

## Diapositiva 2 · Copiar datos a mano no escala

- **Ponente y tiempo:** A · 0:50
- **Idea clave:** hoy hay personas que leen y teclean los datos de los documentos. Queremos saber hasta dónde llega un modelo general sin entrenarlo y cuánto trabajo le ahorra a la persona.
- **Objetivo:** criterio 1. Qué problema hay, por qué importa y a quién afecta, de forma que se entienda sin conocimientos previos.

**Qué decir**

- [Imprescindible] El problema: las organizaciones dedican mucho trabajo manual a leer, clasificar y transcribir los datos de sus documentos. Es lento, caro y propenso a errores. Fuente: `README.md`, «Motivación».
- [Imprescindible] La pregunta del proyecto, tal como está en la diapositiva: «¿Hasta dónde llega un modelo general sin entrenarlo, y cuánto trabajo ahorra a la persona?».
- [Imprescindible] Señalar la imagen: es una factura real del dataset, la 100072, con marca de agua («CONFIDENTIAL»), brillos y sombras. Eso es lo que hace difícil el caso.
- [Opcional] «Un dígito lo cambia todo» anticipa uno de los fallos reales de la diapositiva 10: un código CPT «0260» leído como «0280».

**Explicación no técnica:** para el ordenador, una factura escaneada es solo una imagen: no sabe dónde está el nombre del paciente ni cuál es el total. Hoy lo lee una persona y lo teclea. Queremos que la máquina haga la primera lectura y que la persona solo revise.

**Explicación técnica:** un modelo multimodal recibe imagen y texto. Aquí lo usamos como lector y estructurador: devuelve un JSON con campos fijos por tipo de documento. No hay ajuste fino: solo prompts y un esquema por tipo.

**Datos y ejemplos**

- El ruido del dataset son marcas de agua, brillos y sombras (`README.md`, «Datos»).
- [PENDIENTE P5] No hemos medido cuánto tiempo se ahorra frente a hacerlo a mano. No deis cifras de ahorro.

**Preguntas probables**

- **«¿Por qué no un OCR clásico con reglas?»** No lo hemos comparado, así que no afirmamos que sea mejor. El modelo lee y estructura en un solo paso, sin una plantilla para cada formato. El OCR local (RapidOCR) lo usamos aparte: en las facturas, para señalar en la imagen dónde está cada dato, y en los perfiles, como entrada del modelo.
- **«¿Cuánto tiempo ahorra?»** No lo hemos medido [P5]. Lo que sí medimos es la calidad: en 300 documentos, el 98,3 % de los campos son correctos, así que la persona pasa de teclear a revisar.
- **«¿Por qué no entrenar un modelo propio?»** El enfoque fue usar un modelo general por API, con Groq, que es lo que indicó SDG. Entrenar exige datos etiquetados y una GPU que no teníamos (ADR `modelo-via-api-groq`). Además, entrenar o ajustar modelos queda fuera del alcance (`README.md`, «Fuera del proyecto»).

---

## Diapositiva 3 · Del documento al dato revisado, en una sola aplicación

- **Ponente y tiempo:** A · 0:40
- **Idea clave:** seis pasos de principio a fin en una sola herramienta, con un caso medido y un camino para otros documentos.
- **Objetivo:** criterio 1 y paso a la solución.

**Qué decir**

- [Imprescindible] Recorrer los seis verbos:
  1. **Cargar** una imagen o un PDF, del dataset o subido.
  2. **Clasificar:** factura o informe de alta (o, en los perfiles, qué perfil encaja).
  3. **Extraer** los datos a un JSON validado con el esquema.
  4. **Revisar:** corregir en tablas y marcar como validado.
  5. **Preguntar** al chat sobre el JSON.
  6. **Exportar** a JSON, CSV o Excel. Los perfiles exportan a JSON y CSV.
- [Imprescindible] El caso medido: 1000 imágenes JPEG en inglés, 500 facturas y 500 informes de alta, todas con ruido. Es el dataset público «Noisy Medical Document Images» de Kaggle (`README.md`, «Datos»).
- [Imprescindible] El otro carril: para documentos propios hay perfiles con OCR local, que se cuentan en la diapositiva 7.
- [Opcional] Qué se extrae, según el guion anterior de Héctor:
  - **Factura (13 campos evaluables):** hospital, paciente, diagnóstico y código ICD-10, procedimientos con su código CPT y precio, aseguradora y totales.
  - **Informe de alta (9 campos evaluables):** hospital, paciente, diagnóstico, código ICD-10, evolución, procedimientos y medicación.

**Explicación técnica:** el dataset trae la verdad de referencia de cada documento. La limpiamos en `data/processed/` y quitamos los campos que no se ven en la imagen (ADR `esquemas-extraccion-documental`).

**Preguntas probables**

- **«¿Por qué un dataset de Kaggle y no documentos reales de SDG?»** [PENDIENTE P9: acordad la respuesta]. El guion anterior decía «decisión acordada con SDG»; no añadáis motivos que no consten. Una ventaja práctica: trae la verdad de referencia, que es lo que permite medir.
- **«¿Los documentos son reales?»** [PENDIENTE P6] El repositorio no dice si son sintéticos o reales anonimizados. Hay que comprobarlo en la ficha de Kaggle antes de la defensa.
- **«¿Funciona con otros idiomas o tipos de documento?»** Solo lo hemos medido con estos dos tipos, en inglés. Para otros documentos están los perfiles (diapositiva 7), que todavía no hemos medido.

---

## Diapositiva 4 · Una sola pieza habla con el modelo

- **Ponente y tiempo:** H · 0:45
- **Idea clave:** la interfaz solo presenta, la lógica vive en `src/` y una sola pieza, `cliente.py`, habla con el modelo y valida lo que devuelve.
- **Objetivo:** criterio 2, que se vean las piezas.

**Qué decir**

- [Imprescindible] Recorrer el diagrama de izquierda a derecha: persona → app de Streamlit (solo presentación) → lógica en `src/` → `cliente.py` → Groq, con el modelo `qwen/qwen3.8-27b`.
- [Imprescindible] «Una sola pieza habla con el modelo»: `cliente.py` («la única pieza que habla con la API de Groq», según su cabecera). Pide el JSON, lo valida y, si hace falta, pide corregirlo. Si cambia el modelo, se toca un único sitio.
- [Imprescindible] La evaluación usa la misma tubería que la app: lo que medimos es lo que usa la persona.
- [Opcional] RapidOCR va en local y da texto y cajas. En las facturas solo sirve para señalar datos en la imagen. En los perfiles, su texto sí se envía a Groq (ver la diapositiva 7).
- [Opcional] La clave y el modelo se leen de las variables de entorno `GROQ_API_KEY` y `GROQ_MODEL`, nunca del código. La app arranca con `docker compose up --build -d`.

**Explicación no técnica:** la pantalla es solo un escaparate. El trabajo lo hacen piezas separadas, y solo una de ellas habla con el servicio de IA. Así cada pieza se prueba por separado, y lo que medimos es exactamente lo que usa la aplicación.

**Explicación técnica**

- Cada factura o informe lleva dos llamadas con imagen, una de clasificación y otra de extracción, con `temperature=0` y `response_format={"type": "json_object"}`.
- Ante un 429, un fallo de conexión o un 5xx, el cliente hace hasta 5 llamadas (`MAX_ATTEMPTS`) y respeta la cabecera `retry-after`. El SDK va con `max_retries=0` para que la latencia se mida bien.
- `src/procesamiento_documental/` tiene 15 módulos:
  - `ingesta`, `prompts`, `cliente`, `validacion` y `pipeline`.
  - `revision`, `tablas`, `tablas_perfil`, `exportacion` e `integraciones`.
  - `localizacion` (OCR), `perfiles`, `mensajes`, `metricas` y `demo_errores`.
- No hay base de datos: los resultados y las correcciones viven en la sesión de Streamlit. Los perfiles guardados van a `data/profiles/`.

**Preguntas probables**

- **«¿Por qué Groq?»** Lo indicó SDG. No necesita GPU propia. `qwen/qwen3.8-27b` es el único modelo de Groq que acepta imágenes y modo JSON, así que no había otro entre el que elegir (ADR `modelo-via-api-groq`).
- **«¿Y si Groq retira el modelo?»** Puede pasar, porque está en *preview*. El nombre se lee de `GROQ_MODEL`, así que cambiarlo no toca el código, aunque habría que volver a medir. Cambiar de proveedor sí obligaría a rehacer el cliente y los mensajes de error.
- **«¿Por qué Streamlit?»** Lo propuso SDG. Permite hacer la app en Python sin un frontend aparte, y trae tablas editables, subida de ficheros, descargas y estado de sesión. Se descartaron Gradio y un frontend propio (ADR `interfaz-streamlit`).
- **«¿Por qué `temperature` 0?»** Para que las respuestas sean lo más reproducibles posible al medir. Por eso, al pedir una corrección, se envían los errores: repetir la misma petición daría lo mismo (diapositiva 5).

---

## Diapositiva 5 · El esquema lo validamos nosotros

- **Ponente y tiempo:** H · 0:50
- **Idea clave:** no confiamos en que el modelo ni Groq cumplan el formato. Lo validamos nosotros y, si falla, el modelo lo corrige con los errores concretos.
- **Objetivo:** criterio 2, una decisión con argumentos y datos.

**Qué decir**

- [Imprescindible] Hay un esquema JSON por tipo, solo con lo que se ve en la imagen. Es el contrato: las tablas, la exportación y la evaluación dependen de que la respuesta tenga exactamente esas claves.
- [Imprescindible] El problema: el modo estricto de Groq (`json_schema`) no se aplicaba en estas peticiones. El modelo generaba libremente y Groq rechazaba lo que no cumplía. El 19-11 rechazó con un 400 `json_validate_failed` 11 de 22 extracciones y 2 de 24 clasificaciones, así que se perdía la mitad (`README.md`, «Tecnologías»).
- [Imprescindible] La solución, el bucle del centro:
  1. Pedir solo un objeto JSON.
  2. Validarlo en `cliente.py` con `jsonschema`.
  3. Si no cumple el esquema, devolver al modelo su respuesta con la lista de errores, con un máximo de 3 llamadas (`MAX_FORMAT_ATTEMPTS`).
- [Imprescindible] El código nunca repara el JSON: si el modelo no lo corrige, el fallo queda a la vista.
- [Imprescindible] La cifra: los JSON válidos pasan del 46 % (19-11) al 100 % en la evaluación ampliada, con 300 de 300 documentos (03-12 a 08-12, prompts 1.3).
- [Opcional] La primera medición con la validación en el cliente, la del 26-11 con 24 documentos, ya dio el 95,8 %. Su único documento sin JSON válido fue el que cortó la cuota.
- [Opcional] Anécdota: una de las clasificaciones rechazadas traía un `document_type` fuera del `enum`. Eso sería imposible si Groq aplicara de verdad el modo estricto, y así supimos que solo validaba al final.

**Explicación no técnica:** le damos al modelo un formulario con casillas fijas. Antes, el servicio tiraba el formulario entero si una casilla estaba mal. Ahora lo revisamos nosotros y, si algo falla, se lo devolvemos al modelo señalando qué está mal para que lo corrija.

**Matices, para las preguntas**

- **Las mediciones no son idénticas.** El CSV del 19-11 a las 12:24 no registra la versión exacta de los prompts; solo consta que es anterior a la 1.2. La evaluación ampliada usó la 1.3 y 300 documentos. La mejora suma el cambio de modo y los prompts.
- **Prompts 1.3.** La evaluación ampliada se hizo con `PROMPT_VERSION` 1.3, la misma que usa hoy la app. Las cifras valen tal cual para el flujo médico actual.
- **El bucle de corrección se usó, como mucho, una vez en 300 documentos [P13].** Es una deducción a partir de los tokens, porque el CSV no registra las correcciones:
  - 299 de los 300 documentos tienen exactamente los tokens de entrada de su tipo: 4366 en las facturas y 4302 en los informes de alta. Una corrección los habría aumentado, porque reenvía la respuesta y los errores.
  - Solo el informe de alta 200298 (lote 13) llega a 6936 tokens, con 6 intentos. Probablemente es la única corrección de formato.
  - Los 4 a 6 intentos que registra el CSV en casi todos los documentos son sobre todo reintentos por el límite de uso (429).
  - Lo que evitó las pérdidas fue dejar de pedir `json_schema`. El bucle es una red de seguridad que casi nunca hace falta, pero cuando hace falta salva el documento.

**Preguntas probables**

- **«¿Por qué no arreglar el JSON en el código, por ejemplo rellenando con `null`?»** Ocultaría los errores del modelo, y la evaluación contaría como «leído y ausente» un campo que el modelo ni siquiera devolvió (ADR `validacion-esquema-en-cliente`).
- **«¿Por qué 3 llamadas y no más?»** Cada corrección reenvía la conversación y gasta cuota, que es el recurso escaso: 200 000 tokens al día. Si con 3 no basta, la respuesta se marca como inválida y cuenta como fallo.
- **«¿Por qué no reintentar sin más?»** Con `temperature` 0 saldría la misma respuesta. Los errores cambian el prompt.
- **«¿Un JSON válido es un JSON correcto?»** No. «Válido» quiere decir que cumple el formato. Que los valores sean correctos se mide aparte, frente a la verdad de referencia: 3243 de 3300 campos (diapositiva 10).
- **Apoyo visual:** el anexo A2 tiene las cuatro mediciones (54 %, 46 %, 95,8 % y 100 %), con sus diferencias.

---

## Diapositiva 6 · La persona tiene la última palabra y el chat no inventa

- **Ponente y tiempo:** R · 0:45
- **Idea clave:** el modelo propone y la persona corrige y valida. El chat no puede inventar un dato: solo elige dónde está.
- **Objetivo:** criterio 2.

**Qué decir**

- [Imprescindible] **Revisar y validar.** Los datos se corrigen en tablas editables. «Marcar como validado» solo se activa si el JSON editado es válido. Y solo se exporta lo que una persona ha validado, no lo que haya en pantalla (comentario de `src/app.py`).
- [Imprescindible] **Preguntar sin inventar.** El modelo traduce la pregunta a una ruta del JSON, como `financials.total_charges`, y Python lee el valor. Todo valor que se muestra existe en el JSON.
- [Imprescindible] **Avisar de las correcciones.** Si la respuesta usa un dato que corrigió una persona, lo dice (`integraciones.py`).
- [Opcional] **Señalar el dato.** La respuesta resalta en la imagen la caja donde está el dato, con el OCR local. Solo la dibuja si encuentra el texto con una confianza de al menos 0,5; si no, dice que no lo ha localizado.

**Explicación no técnica:** el chat no responde de memoria. Busca el dato en la ficha que la persona ya ha revisado y lo copia tal cual. Si una persona cambió ese dato, la respuesta lo dice.

**Explicación técnica**

- El chat envía a Groq el JSON, la pregunta y los 10 últimos mensajes, sin la imagen. Groq devuelve una acción (`lookup`, `clarify` u `out_of_scope`) y las rutas, nunca los valores (ADR `consulta-por-rutas-json`).
- El «campo adicional», para pedir un dato que no está en el esquema, sí reenvía la imagen. El dato se guarda aparte, en `additional_fields`.
- El prompt trata los valores del JSON y el historial como datos, nunca como instrucciones, para protegerse de la inyección de prompts.
- **Sobre la ilustración:** la burbuja «Total de cargos: 796.0» es un ejemplo; la redacción exacta de la app puede ser otra.

**Preguntas probables**

- **«¿Por qué no mandar la imagen con cada pregunta (Visual QA)?»** Hay tres motivos (ADR `consulta-por-rutas-json`):
  - Podría responder con un valor distinto del de la tabla.
  - Ignoraría las correcciones de la persona.
  - Cada pregunta gastaría los tokens de una imagen.
- **«¿Puede hacer cálculos, como sumas?»** No, a propósito: solo recupera valores explícitos. Si la pregunta es ambigua o falta el dato, pide una aclaración. Si no trata del documento, la rechaza.
- **«Si solo busca en un JSON, ¿para qué hace falta el modelo?»** Las preguntas llegan en castellano y con sinónimos («¿de cuánto es la factura?»), y las claves están en inglés (`financials.total_charges`). Traducir la pregunta a una ruta es justo lo que el modelo hace bien.

---

## Diapositiva 7 · No solo facturas: perfiles para otros documentos

- **Ponente y tiempo:** R · 0:35
- **Idea clave:** la herramienta no se queda en el caso médico. Con un perfil, la misma revisión, el chat y la exportación sirven para documentos propios.
- **Objetivo:** criterio 2. Muestra la utilidad real y que respondimos a una petición de SDG.

**Qué decir**

- [Imprescindible] Los cinco pasos de la lista:
  1. **OCR local:** RapidOCR saca el texto y sus cajas, también de un PDF (sus páginas se convierten en imágenes con pypdfium2).
  2. **El modelo propone los campos** a partir del texto y de la posición de cada bloque.
  3. **La persona edita el perfil** y lo guarda en `data/profiles/`.
  4. **Extracción con evidencias:** cada dato extraído cita los bloques del OCR de los que sale, con IDs como `p1-b7` (página 1, bloque 7), y la app resalta esas cajas.
  5. **Detección automática:** con «Detectar automáticamente», el modelo elige entre los perfiles guardados el que encaja. Solo recibe el texto del OCR, hasta 4000 caracteres.
- [Imprescindible] Es una petición de SDG: en la reunión del 06-11 pidieron modularizar el código para reutilizarlo con otros datos.
- [Imprescindible] La etiqueta «Aún sin medir»: los perfiles no se han evaluado. Las cifras de las diapositivas 9 y 10 son solo del caso médico.

**Explicación no técnica:** un perfil es como una plantilla que la máquina propone y la persona ajusta: qué datos hay que sacar de este tipo de documento. Una vez guardado, el siguiente documento parecido se reconoce solo.

**Explicación técnica**

- En los perfiles, el modelo trabaja sobre el texto y las cajas del OCR, no sobre la imagen. Todas las llamadas pasan por la misma validación del esquema y el mismo bucle de corrección de `cliente.py`.
- El esquema JSON de cada perfil se genera a partir de sus campos (`perfiles.py`). La revisión usa una tabla `Campos` para los datos sueltos y una tabla por lista, por ejemplo `transactions[]` (`README.md`).
- Si ningún perfil guardado encaja, la app lo dice y pasa a proponer uno nuevo.

**Preguntas probables**

- **«¿Cómo sabéis que funciona bien?»** No lo sabemos con números: no lo hemos medido, y lo decimos. Lo que se ve en la demo es que funciona de principio a fin. Medirlo es el siguiente paso (diapositiva 11).
- **«Si el OCR es local, ¿los datos no salen del equipo?»** Sí salen: el texto que reconoce el OCR se envía a Groq para proponer campos, detectar el perfil y extraer. Lo que es local es el reconocimiento de caracteres.
- **«¿Por qué texto del OCR y no la imagen?»** Así cada dato puede citar el bloque del que sale y la app puede señalarlo. [Opcional] No consta en un ADR; si insisten, decid que es la decisión de diseño de la implementación de perfiles.

---

## Diapositiva 8 · Demo: una factura del dataset, de principio a fin

- **Ponente y tiempo:** R · 2:20
- **Idea clave:** la herramienta funciona de principio a fin con un documento del dataset y, en 30 s, con un documento distinto gracias a los perfiles.
- **Objetivo:** criterio 3, la demostración.

**Qué decir**

- [Imprescindible] Mientras procesa, contad lo que pasa: clasifica, extrae, valida y el OCR lee la imagen.
- [Imprescindible] Si algo se atasca más de 20 s o salta un 429, id al vídeo de respaldo: 14 + Intro.

El recorrido paso a paso y el plan de contingencia están en «Guion de la demo», más abajo. Los tiempos de la diapositiva son los del recorrido.

---

## Diapositiva 9 · Cumple los cuatro objetivos de calidad

- **Ponente y tiempo:** H · 0:50
- **Idea clave:** con 300 documentos se cumplen los 4 objetivos de calidad, y con margen.
- **Objetivo:** criterio 3, con evidencia concreta.

**Qué decir**

- [Imprescindible] Cómo se midió, en la evaluación ampliada:
  - Del 03-12 al 08-12-2026, con 300 documentos: 150 facturas y 150 informes de alta, el 30 % del dataset.
  - Los tres integrantes evaluaron, cada uno con su clave de Groq, 15 lotes de 20 documentos que no comparten ninguno.
  - Prompts 1.3, que son los de la app, y `temperature` 0.
  - Se usó `script/evaluar_metricas.py`, la misma tubería que la app, y los lotes se juntaron con `script/agregar_evaluacion.py`.
- [Imprescindible] Los 4 objetivos de `specs/evaluacion-metricas.md`. La barra azul es lo medido y la marca vertical, el objetivo:

  | Objetivo | Umbral | Resultado |
  |---|---|---|
  | Clasificación | mín. 95 % | 100 % (300 de 300) |
  | JSON válidos | mín. 90 % | 100 % (300 de 300) |
  | Latencia p95 por imagen | máx. 10 s | 6,35 s (media 3,40 s) |
  | Coste de las 1000 imágenes | máx. 10 USD | 4,82 USD |

- [Imprescindible] Ningún documento se quedó sin procesar. Los dos que cortó la cuota, en los lotes 5 y 6, se repitieron el 08-12.
- [Opcional] Latencia y coste usan una escala de 0 a 12 en la gráfica, para que quepa el umbral de 10.

**Matices: decidlos si preguntan, sin esconderlos**

- **Latencia.** Es la suma de la clasificación y la extracción de cada imagen. Las esperas por el límite de uso no cuentan:
  - Con ellas, el tiempo medio por documento del agregado es de 45,1 s, pero eso mide la cuota, no el modelo.
  - Solo 1 de los 300 documentos pasó de 10 s (11,5 s). Por eso el p95 cumple.
  - La p95 sube frente a los 2,78 s del 26-11: con 300 documentos aparece más la cola de respuestas lentas de Groq. No hemos investigado la causa.
- **Coste.** Sale de los tokens que informa Groq, a 0,80 USD por millón de entrada y 4,00 USD por millón de salida (anexo A3):
  - Datos: 1 302 834 tokens de entrada y 100 567 de salida.
  - Resultado: 1,44 USD la muestra, y 1,44 / 300 × 1000 = 4,82 USD.
  - Ya no es una cota inferior, porque todos los documentos llegaron al modelo. Incluye las correcciones de formato.
- **Mediciones anteriores.** La del 26-11, con 24 documentos y prompts 1.2, ya cumplía los cuatro objetivos, aunque la clasificación quedaba justa (95,8 %) por un documento que cortó la cuota. No entra en el agregado porque usó otra versión de los prompts.

**Preguntas probables**

- **«¿300 documentos es una muestra representativa?»** Es el 30 % del dataset y está equilibrada: 150 de cada tipo, elegidos al azar con una semilla fija (42). Un fallo mueve el acierto en 0,3 puntos, frente a los 4 puntos de la muestra de 24.
- **«¿Por qué no los 1000?»** Por la cuota: 200 000 tokens al día por clave dan para unos 20 documentos. Con tres claves llegamos a 300 en 6 días. Los 1000 habrían llevado unos 17 días con las tres claves.
- **«¿Cómo os repartisteis el trabajo sin repetir documentos?»** Cada lote es un tramo distinto de una lista barajada una sola vez, y el número de lote sale del integrante y del día. Un lote cortado se puede terminar otro día sin repetir lo hecho, y el agregador rechaza los documentos repetidos y la mezcla de modelos o de versiones de los prompts (`specs/evaluacion-ampliada.md`).
- **«¿Qué significa p95?»** Que el 95 % de las imágenes tardó 6,35 s o menos.
- **«¿Dónde se ve esto?»** En la app, en la pestaña «Reporte de métricas», sección «Evaluación agregada», con la tabla de cada documento.

---

## Diapositiva 10 · Los fallos son de lectura

- **Ponente y tiempo:** H · 0:35
- **Idea clave:** el 98,3 % de los campos son correctos (3243 de 3300). Los fallos se concentran en los informes de alta y son de lectura: una letra, un dígito o una lista que no se lee entera. Ninguno es de formato.
- **Objetivo:** criterio 3, análisis de la calidad con ejemplos reales.

**Qué decir**

- [Imprescindible] La cifra grande: el 98,3 % de los campos coinciden con la verdad de referencia. Fallan 57 de 3300: 48 incorrectos y 9 ausentes.
- [Imprescindible] Las dos tarjetas pequeñas: las facturas salen casi perfectas, con 142 de 150 documentos sin ningún error. Los informes de alta cuestan más: 105 de 150.
  - Por campos, las facturas aciertan 1941 de 1950 (99,5 %) y los informes, 1302 de 1350 (96,4 %).
- [Imprescindible] Los tres tipos de fallo, uno por tarjeta:
  1. **Factura 100469, una letra:** la dirección del hospital es «Ida Scudder Road, Vellore, Tamil Nadu 632004», y el modelo leyó «Ila». Es el mismo error que vimos el 26-11 con la factura 100072, la de la demo.
  2. **Factura 100352, un dígito:** el código CPT de «IV Therapy» es «0260», y el modelo leyó «0280». Las listas se comparan enteras, así que falla todo el campo `procedures`.
  3. **Informe de alta 200379, lista incompleta:** los procedimientos son «IV Therapy», «Pharmacy Services», «Hepatic Function Panel» y «Lipid Panel». En la imagen, la lista empieza al final de una línea y sigue en la siguiente, y el modelo solo leyó el primero.
- [Imprescindible] La conclusión: por eso hace falta la revisión humana, sobre todo en los informes, y la app la pone fácil.
- [Opcional] En las fichas de la tarjeta 3, «Pharmacy» y «Hepatic Panel» son abreviaturas de «Pharmacy Services» y «Hepatic Function Panel».

**Datos y fuentes**

- Las cifras salen del agregado (`resultados/evaluacion_agregada.csv`) y del README.
- El agregado no guarda los valores extraídos. Las lecturas del modelo salen de `output/` de los 5 lotes de Alejandro (100 documentos), y las verdades de referencia están comprobadas en las imágenes, como muestran los recortes:

![Factura 100469: Ida Scudder Road](assets/imagenes/recorte-100469-direccion.jpg)

![Factura 100352: CPT 0260, IV Therapy](assets/imagenes/recorte-100352-cpt.jpg)

- **Qué falla en esos 100 documentos.** Tienen 17 campos mal en 16 documentos:
  - 10 son listas de procedimientos de los informes: incompletas, cortadas por un salto de línea o, dos veces, sustituidas por un procedimiento que no está en la lista.
  - 4 son el medicamento «Benzonatate», leído como «Benzonate».
  - 2 son la dirección «Ida» de las facturas, leída como «Ila» y como «Idea».
  - 1 es el CPT «0260», leído como «0280».

  No sabemos el reparto exacto en los otros 200 documentos, porque sus CSV de `output/` están en los equipos de Héctor y Rodrigo.

**Preguntas probables**

- **«¿Por qué fallan más los informes?»** Las facturas son tablas con un campo por celda. En los informes, los procedimientos y la medicación van en texto corrido, a veces partidos entre líneas, y basta con que falte un elemento para que falle toda la lista.
- **«¿Por qué fallan esos campos?»** Por leer caracteres en imágenes con ruido (una letra, un dígito, un nombre de fármaco poco común) y por las listas largas.
- **«¿Habéis medido precisión y exhaustividad (*recall*)?»** Medimos el acierto por campo y por documento frente a la verdad de referencia limpia. La comparación ignora mayúsculas y espacios, y las listas se comparan completas y en orden. No hemos calculado precisión ni exhaustividad por campo.
- **«¿Repetiríais la medición y saldría igual?»** Con `temperature` 0 debería salir muy parecida, pero no está garantizado: el servicio puede cambiar. Un indicio de que estos errores son sistemáticos y no azar: «Ila» por «Ida» salió el 26-11 en la factura 100072 y en diciembre en la 100469, que son documentos distintos del mismo hospital.

---

## Diapositiva 11 · Lo que todavía no sabemos

- **Ponente y tiempo:** A · 0:30
- **Idea clave:** contar los límites antes de que nos los pregunten, con un siguiente paso acotado.
- **Objetivo:** criterio 3, con limitaciones honestas y un trabajo futuro acotado.

**Qué decir**

- [Imprescindible] **La cuota limita la escala:** con 200 000 tokens al día por clave, llegar a 300 documentos llevó 6 días y las claves de los tres. Para producción haría falta un nivel de pago de Groq.
- [Imprescindible] **1 de cada 6 documentos tiene algún error** (53 de 300). En los informes de alta son 3 de cada 10 (45 de 150). Por eso siempre revisa una persona: la revisión forma parte del diseño, no es un añadido.
- [Imprescindible] **API externa en *preview*:** las imágenes (y, en los perfiles, el texto del OCR) salen del equipo, y el modelo puede retirarse.
- [Imprescindible] **Perfiles sin medir.**
- [Imprescindible] **Siguiente paso:** medir los perfiles y mejorar la lectura de las listas de los informes, que es donde se concentran los fallos.
- [Opcional] Solo cubre dos tipos de documento médico, en inglés.

**Preguntas probables**

- **«¿Cómo mejoraríais las listas?»** No lo hemos probado. Las ideas son pedir en el prompt que se lea la lista hasta el final aunque cambie de línea, o usar el texto del OCR como apoyo, como en los perfiles. Habría que volver a medir.
- **«¿Por qué no inferencia local?»** Requiere una GPU que no tenemos, y está fuera del alcance del proyecto (`README.md`, «Fuera del proyecto»; ADR `modelo-via-api-groq`).
- **«¿Cumple el RGPD?»** No lo hemos evaluado; hemos trabajado con un dataset público. Con documentos reales habría que revisarlo antes de enviar nada fuera.

---

## Diapositiva 12 · Un modelo general, fiable por diseño

- **Ponente y tiempo:** A · 0:20
- **Idea clave:** tres ideas, en positivo.
- **Objetivo:** cerrar con lo conseguido.

**Qué decir**

- [Imprescindible] **98,3 % de campos correctos en 300 documentos, sin entrenar ningún modelo.**
- [Imprescindible] **Fiable por diseño:** esquema validado, un chat que no inventa y una persona que valida.
- [Imprescindible] **Usable y reutilizable:** de la imagen al Excel en la misma aplicación, y perfiles para otros documentos.
- [Imprescindible] Dar paso a las preguntas.

---

## Diapositiva 13 · Gracias · ¿Preguntas?

- Se queda fija durante los 5 min de preguntas.
- Responde quien hizo esa parte.
- Si nadie sabe algo, decidlo y explicad cómo se comprobaría.
- Para apoyar una respuesta, id al anexo tecleando su número de diapositiva y pulsando Intro (A1 es la 15, A2 la 16, A3 la 17 y A4 la 18). Para volver a «Gracias», 13 + Intro.

## Anexos (fuera del tiempo)

| Anexo | Contenido | Para qué pregunta |
|---|---|---|
| A0 · Demo en vídeo | El vídeo de respaldo | Solo si falla la demo (14 + Intro) |
| A1 · Cómo hemos trabajado | 429 pruebas, 7 ADRs, 6 specs, Ruff, Docker y `AGENTS.md` | «¿Cómo habéis trabajado?», «¿Habéis usado asistentes de IA?» |
| A2 · JSON válidos en las cuatro mediciones | 54 % (11-11), 46 % (19-11), 95,8 % (26-11) y 100 % (evaluación ampliada) | «¿Cómo llegasteis a la validación en el cliente?» |
| A3 · Cómo sale el coste | El cálculo de los 4,82 USD | «¿De dónde sale el coste?» |
| A4 · Si algo falla, la app lo explica | 6 de los 20 fallos simulados | «¿Qué pasa si se cae Groq o se agota la cuota?» |

**Datos de los anexos**

- **A1.**
  - 429 pruebas según `pytest --collect-only`, en 18 ficheros. Usan respuestas simuladas y una clave falsa, sin red ni cuota.
  - 7 ADRs: 5 de la solución, más `linter-ruff` y `configuracion-asistentes`.
  - 6 specs, todas en estado «Hecha». La última es `evaluacion-ampliada`.
- **A2.** `README.md`, tabla de ejecuciones.
  - **11-11:** prompts 1.0, 40 documentos de los que llegaron 26. Groq rechazó 12 extracciones y la cuota cortó el resto; además, los esquemas eran anteriores a su revisión.
  - **19-11:** `json_schema` estricto.
  - **26-11:** prompts 1.2, 24 documentos. El único fallo fue un documento que cortó la cuota.
  - **03/08-12:** evaluación ampliada, prompts 1.3, 300 documentos en 15 lotes. Ningún fallo.
  - No son del todo comparables: cambian la muestra, los esquemas y los prompts. El paso del 54 % al 46 % no significa que el modelo empeorara.
- **A3.** Precios de Groq: 0,80 USD por millón de tokens de entrada y 4,00 USD por millón de salida (`DEFAULT_INPUT_PRICE` y `DEFAULT_OUTPUT_PRICE` de `metricas.py`, consultados el 03-12-2026).
  - Entrada: 1 302 834 × 0,80 / 1 000 000 = 1,042 USD. Salida: 100 567 × 4,00 / 1 000 000 = 0,402 USD.
  - Muestra de 300 documentos: 1,44 USD. Para 1000 imágenes: 1,44 / 300 × 1000 = 4,82 USD.
  - No es una cota inferior: los 300 documentos llegaron al modelo. Los 429 no gastan tokens.
- **A4.** Los nombres son los valores de `?fallo=` de `src/procesamiento_documental/demo_errores.py`. Para enseñarlos hay que arrancar la app en local con `DEMO_ERRORES=1`, porque `docker-compose.yml` no pasa esa variable al contenedor.

---

## Guion de la demo

### Preparación

- [ ] Ensayar la demo completa con cronómetro al menos dos veces.
- [ ] Comprobar el `.env`, con `GROQ_API_KEY` y `GROQ_MODEL` (no lo enseñéis en pantalla).
- [ ] Arrancar la app. Con Docker:

  ```powershell
  docker compose up --build -d
  ```

  O en local, con el modo de fallos simulados disponible:

  ```powershell
  $env:DEMO_ERRORES = "1"
  .\.venv\Scripts\python.exe -m streamlit run src/app.py
  ```

  En este modo, la URL sin `?fallo=` es la app normal, que llama a Groq de verdad.
- [ ] **Perfil del extracto, creado antes de la defensa [P8]:**
  1. En la barra lateral, poned «Origen» en «Subir documentos» y subid `data/raw/extracto-bancario-banesto.jpg`.
  2. En «Perfil documental», elegid «Proponer un perfil nuevo con OCR» y pulsad «Proponer campos a partir del OCR».
  3. Revisad los campos y pulsad «Guardar perfil». Queda en `data/profiles/`, también con Docker, porque `data/` está montado como volumen.
  4. Probad que «Detectar automáticamente» lo elige con el documento que vayáis a enseñar. Usad los extractos de Banesto o del Banco Bilbao, no `extracto_banco.jpg`, que lleva la marca de un comparador.
- [ ] **Documento médico:** la factura `med_doc_bill_100072_noisy.jpg`. El 26-11, el modelo leyó «Ila Scudder Road» donde pone «Ida Scudder Road», así que es un error real que se puede corregir en directo [P4: comprobad en el ensayo que se repite]. En la evaluación ampliada, la factura 100469, del mismo hospital, volvió a leer «Ila», y la 100315 leyó «Idea». Si la 100072 no lo repite en el ensayo, probad con la 100469.
- [ ] **Cuota:** no ejecutéis `script/evaluar_metricas.py` el día de la defensa. Una ejecución gasta unos 108 000 tokens de los 200 000 diarios.
- [ ] Probar en Teams que se comparte la pantalla de vuestro portátil, con el zoom del navegador alto para que se lea al proyectar.
- [ ] Grabar el vídeo de respaldo, insertarlo en el anexo A0 (diapositiva 14: Insertar > Vídeo > Este dispositivo) y subirlo también al Campus [P2].

### Recorrido (2:20)

| Tiempo | Acción | Qué decir |
|---|---|---|
| 0:00–0:20 | Con «Origen» en «Dataset local», elegir `med_doc_bill_100072_noisy.jpg` y pulsar «Procesar documento». | «Clasifica y extrae con dos llamadas al modelo; mientras, el OCR local lee la imagen». |
| 0:20–0:45 | Enseñar el tipo, que el JSON es válido y las tablas. Comparar la dirección del hospital con la imagen y corregirla en la tabla. | «Aquí ha leído *Ila*; en la imagen pone *Ida*. Lo corrijo». |
| 0:45–1:00 | Pulsar «Marcar como validado». | «La persona tiene la última palabra. El botón solo se activa si el JSON es válido». |
| 1:00–1:30 | En «Consulta al documento», preguntar «¿Cuál es la dirección del hospital?» y después «¿Cuál es el total de cargos?». | «Responde con el dato validado y avisa de que lo corrigió una persona. En la segunda, la caja señala dónde está el dato». |
| 1:30–1:50 | Volver a «Documento» y descargar el Excel. | «Se exporta lo que ha validado la persona, no la respuesta original del modelo». |
| 1:50–2:20 | Cambiar «Origen» a «Subir documentos», subir el extracto, dejar «Perfil documental» en «Detectar automáticamente» y pulsar «Procesar documento». | «Otro documento, sin esquema previo: reconoce el perfil que guardamos y extrae sus campos, cada uno con su caja. Esto todavía no está medido». |

Si el total no dibuja caja, no insistáis [P4]. Para un campo corregido, el OCR busca el valor; como «Ila» no aparece en la imagen, puede que la dirección salga como «no localizada». Por eso la caja se enseña con la pregunta del total.

### Plan de contingencia

- **«Procesar documento» tarda más de 20 s o sale el aviso de cuota (429):** decid «esto es justo el límite de uso de Groq del que hablábamos» e id al vídeo con 14 + Intro.
- **Falla Teams:** como mucho, un intento de reconexión. Después, 14 + Intro y el vídeo.
- **El modelo no repite el error de lectura:** corregid cualquier otro campo y explicadlo como ejemplo.
- **El chat pide una aclaración:** es el comportamiento previsto. Leedla en voz alta y elegid la opción.
- **No se detecta el perfil:** la app dice «Ningún perfil guardado encaja con este documento». Elegid el perfil a mano en «Perfil documental» y recordad que la detección no está medida.
- **La demo se alarga:** saltad el tramo del perfil y contadlo con la diapositiva 7.

---

## Glosario

| Término | Significado |
|---|---|
| ADR | Registro de una decisión de arquitectura, con su motivación y sus alternativas. Están en `decisions/`. |
| API | Interfaz para usar un servicio desde el código; aquí, la de Groq. |
| Bloque OCR | Cada línea que reconoce el OCR, con su texto, su caja y un ID estable del tipo `p1-b7` (página 1, bloque 7). |
| Clasificación | Decidir si la imagen es una factura (`bill`) o un informe de alta (`discharge_summary`). |
| CPT | Código de procedimiento médico de EE. UU. que aparece en las facturas. |
| Cuota y error 429 | Límite de uso de Groq: 200 000 tokens al día en el nivel `on_demand`. El 429 es el código HTTP de «demasiadas peticiones». |
| `DEMO_ERRORES` | Variable de entorno que activa los 20 fallos simulados con `?fallo=<nombre>` en la URL. |
| Docker | Herramienta que empaqueta la app con sus dependencias; se arranca con `docker compose up --build -d`. |
| Esquema JSON | Definición de las claves y los tipos que debe tener la respuesta. Hay uno por tipo de documento y otro por perfil. |
| Evidencia | Lo que respalda un dato: en el chat, la ruta del JSON; en los perfiles, los bloques OCR citados. La app resalta sus cajas. |
| Extracción | Pasar los datos de la imagen a un JSON que cumple el esquema de su tipo. |
| Groq | Proveedor de inferencia en la nube, indicado por SDG. |
| ICD-10 (CIE-10) | Código de diagnóstico. |
| JSON | Formato de texto estructurado en pares clave-valor. |
| `json_object` y `json_schema` | Dos modos de salida de Groq. El primero solo garantiza un objeto JSON. El segundo debería ajustarse al esquema, pero en estas peticiones no lo aplicaba. |
| `json_validate_failed` (400) | Rechazo de Groq cuando la salida no cumple lo pedido. |
| Latencia p95 | Tiempo por debajo del cual queda el 95 % de las imágenes. |
| Modelo multimodal | Modelo que recibe imagen y texto. |
| OCR | Reconocimiento óptico de caracteres. Aquí es RapidOCR, en local. |
| Perfil documental | Conjunto de campos para un tipo de documento sin esquema previo. Lo propone el modelo, lo ajusta la persona y se guarda en `data/profiles/`. |
| *Preview* | Modelo en fase de prueba en Groq, que puede retirarse sin aviso. |
| `PROMPT_VERSION` | Versión de los prompts. La actual es la 1.3; los de clasificación y extracción médica son los mismos que en la 1.2, con la que se midió. |
| pypdfium2 | Librería que convierte las páginas de un PDF en imágenes para el OCR. |
| Ruta JSON | Dirección de un dato dentro del JSON, por ejemplo `patient.name` o `procedures[0].cpt`. |
| Spec | Encargo con criterios de aceptación. Están en `specs/`. |
| Streamlit | Librería de Python para hacer aplicaciones web de datos. |
| `temperature` | Grado de aleatoriedad del modelo. Con 0 es lo más determinista posible. |
| Token | Unidad de texto (o de imagen) por la que la API cobra y pone límites. |
| Verdad de referencia | Valores correctos de cada documento, limpios en `data/processed/`, con los que se mide. |
| Visual QA | Preguntar al modelo sobre la imagen. Se rechazó (ADR `consulta-por-rutas-json`). |

## Preguntas frecuentes generales

- **«¿Qué ha aportado cada uno?»** Que responda cada uno de su parte. Según el historial de git:
  - Rodrigo: la interfaz, el chat, el OCR, los perfiles y Docker.
  - Héctor: los esquemas, los prompts, la evaluación, la validación en el cliente, los ADRs y la documentación de arquitectura.
  - Alejandro: la ingesta, el cliente, la tubería, las specs, la edición y validación, la exportación, los mensajes de error y el modo de fallos simulados.
- **«¿Cómo habéis trabajado?»** Con specs con criterios de aceptación, ADRs, pruebas automáticas y Ruff (anexo A1). Hubo reuniones con SDG el 08-10, el 22-10 y el 06-11.
- **«¿Habéis usado asistentes de IA?»** Sí. La configuración está en el ADR `configuracion-asistentes` y en `AGENTS.md`, con reglas comprobables (Ruff en verde, nada de claves en el código, no tocar `data/raw/`). El uso se describe en `docs/uso-asistentes-ia.pdf` [P12: repasadlo antes].
- **«¿Qué haríais distinto?»** Esta respuesta es vuestra: no consta en el repositorio. Una idea apoyada en lo medido: repartir la evaluación en lotes desde el principio. La cuota cortó la ejecución del 11-11 y la del 19-11 por la tarde, y el 26-11 dejó fuera un documento; con los lotes entre los tres llegamos a 300 documentos sin perder ninguno.
- **«¿Cuánto costaría procesar los 1000 documentos?»** Unos 4,82 USD, según los tokens de los 300 documentos evaluados (anexo A3).
- **«¿Y si el dato que busco no está en el JSON?»** Para eso está el «campo adicional»: sí envía la imagen y guarda el dato aparte.
- **«¿Qué pasa con un documento que no es ni factura ni informe de alta?»** En el flujo del dataset, la app lo avisa en castellano (escenario `no-reconocido`). Si es un documento subido, se puede procesar con un perfil.
- **«¿Y si se cae Groq o se agota la cuota?»** La app lo explica en castellano y dice qué hacer, con el detalle técnico plegado aparte. Hay 20 fallos simulados para enseñarlo sin gastar cuota (anexo A4).
- **«¿Y si el documento trae texto que intenta manipular al modelo?»** Los prompts tratan los valores del JSON, el historial y el texto del OCR como datos, nunca como instrucciones (`prompts.py`). No consta que se haya probado con documentos maliciosos.

## Puntos débiles y cómo abordarlos

| Punto débil | Cómo abordarlo |
|---|---|
| No se han evaluado los 1000 documentos, solo 300. | Es el 30 % del dataset, equilibrado y elegido al azar con semilla fija. Lo limita la cuota: los 1000 habrían llevado unos 17 días con las tres claves. |
| Los informes de alta fallan bastante más que las facturas (105 / 150 frente a 142 / 150 documentos perfectos). | Decirlo: está en la diapositiva 10. Los fallos son listas de texto corrido; la persona los corrige en la tabla y mejorarlas es el siguiente paso. |
| El detalle de qué campo falla solo lo tenemos de 100 documentos. | Las cifras globales sí son de los 300. El agregado no guarda valores extraídos a propósito (`specs/evaluacion-ampliada.md`); el detalle está en los CSV de `output/` de cada integrante. |
| Los perfiles no están medidos. | Decirlo antes de que lo pregunten (está en la diapositiva). Medirlos es el siguiente paso. |
| En los perfiles, el texto del OCR sale hacia Groq. | No decir nunca que «nada sale del equipo». Lo local es el reconocimiento de caracteres. |
| Se usó un dataset de Kaggle en lugar de documentos de SDG. | Dar la respuesta acordada [P9]. No inventar motivos. |
| Los usos de la propuesta CU-11 (validación regulatoria, fraude) no están cubiertos. | El alcance es clasificación, extracción, revisión y consulta; las reglas de negocio quedaron fuera de forma explícita (`README.md`). El JSON validado es la base sobre la que se aplicarían. |
| Dependencia de Groq y de un modelo en *preview*. | Hay un único punto de contacto (`cliente.py`) y el modelo se lee de una variable de entorno. |
| 1 de cada 6 documentos trae algún error (3 de cada 10 informes). | La revisión humana forma parte del diseño. Los errores son de lectura, y la app permite corregirlos y avisa de lo corregido. |
| La heurística de procedimientos con coma. | `split_procedures` parte por las comas y vuelve a unir los nombres conocidos (`PROCEDURES_WITH_COMMA`). Un nombre nuevo con coma acaba partido, y así está documentado en `pipeline.py`. |
| La latencia p95 (6,35 s) es más del doble que la del 26-11 (2,78 s). | Sigue por debajo de 10 s. Con 300 documentos se ve mejor la cola de respuestas lentas de Groq; solo uno pasó de 10 s. |
| No hay medida del tiempo que se ahorra [P5]. | No inventar cifras. Decir que medimos la calidad, no el tiempo de la persona. |

## Contradicciones detectadas (sin resolver)

Las señalo para que no os pillen por sorpresa; ninguna está corregida.

- **C1.** El encargo pedía los entregables en `docs/presentacion/`, pero la carpeta real es `docs/Presentación/`. Están en la carpeta real.
- **C2.** Las cifras del 26-11 no se pueden comprobar en este equipo: `output/` no tiene sus CSV. Ya no afecta a la presentación, que usa las de la evaluación ampliada, versionadas en `resultados/`.
- **C3.** La propuesta CU-11 habla de documentos reales de SDG, de endpoints facilitados y de usos como el fraude o la validación regulatoria. El proyecto usa un dataset público de Kaggle y Groq, y deja fuera las reglas de negocio.
- **C4.** `docs/Planificación.pdf` llama a la consulta «Visual QA» o «preguntas sobre la imagen», pero el ADR `consulta-por-rutas-json` rechaza Visual QA: el chat no envía la imagen.
- **C5.** El README pone el «indicador de evidencia» fuera del proyecto «sin condiciones», pero hoy la app resalta en la imagen las cajas de las evidencias del chat, y los perfiles devuelven los IDs de bloque de cada dato. No es el «fragmento de texto literal» que describe el README, pero el tribunal puede verlo como lo mismo.
- **C6.** El guion anterior hablaba de 227 pruebas; hoy `pytest --collect-only` recoge 429.
- **C7.** El guion anterior decía que el OCR «no envía nada fuera». Es cierto en el flujo médico, pero en los perfiles el texto del OCR sí se envía a Groq.
- **C8.** El README dice que la ejecución del 26-11 a las 19:01 usó los prompts 1.2, pero la subida a 1.3 (commit `83700b6`) es de ese mismo día a las 16:57. Probablemente la máquina que midió aún no la tenía; en cualquier caso, los prompts médicos son iguales. La evaluación ampliada ya registra la versión en cada fila (1.3).

## Suposiciones de este guion y de la presentación

- El reparto de ponentes y los tiempos son una propuesta a partir de la autoría en git.
- El documento de la demo (factura 100072) se propone por su error real en la medición. Hay que comprobar que se repite.
- Los ejemplos de la diapositiva 10 y el reparto de fallos por campo salen de los 100 documentos de los lotes de Alejandro, los únicos con la respuesta del modelo en este equipo. Suponemos que los otros 200 fallan de forma parecida, porque sus recuentos por tipo son similares.
- «1 de cada 6» son 53 de 300 documentos (17,7 %). «3 de cada 10» son 45 de 150 informes de alta.
- Los 4,82 USD por 1000 imágenes son el cálculo de `metricas.py` con los precios por defecto: 1,4445 USD / 300 × 1000.
- La deducción de que hubo una sola corrección de formato en 300 documentos se basa en los tokens, no en un registro de las correcciones.
- La ilustración de la portada y la burbuja del chat de la diapositiva 6 son ejemplos con datos reales de la factura 100072, no capturas de la app.
- El tramo del perfil en la demo depende de haber guardado antes el perfil del extracto.
- En la portada y en «Gracias» hay texto en lugar de los logos de la USC y de SDG.

## Pendientes

- [x] **P1.** Ya no hace falta: la presentación usa la evaluación ampliada, y sus ejemplos se han comprobado con los CSV de `output/` de Alejandro.
- [ ] **P2.** Grabar el vídeo de respaldo, insertarlo en el anexo A0 (diapositiva 14) y subirlo al Campus junto al PDF.
- [ ] **P3.** Opcional: sustituir el marcador de la diapositiva 8 por una captura real de la app.
- [ ] **P4.** En el ensayo, comprobar que la factura 100072 repite «Ila» (en diciembre lo hizo la 100469, del mismo hospital) y que «¿Cuál es el total de cargos?» dibuja la caja.
- [ ] **P5.** No hay medida del ahorro de tiempo: no dar cifras.
- [ ] **P6.** Comprobar en la ficha de Kaggle si las imágenes son sintéticas o reales anonimizadas.
- [ ] **P7.** Decidir si se ponen los logos de la USC y de SDG (si se pueden usar).
- [ ] **P8.** Crear el perfil del extracto y probar su detección automática con el documento de la demo.
- [ ] **P9.** Acordar la respuesta sobre Kaggle y Groq frente a los documentos reales y los endpoints de SDG.
- [ ] **P10.** Cerrar el reparto y hacer un ensayo completo cronometrado, con los relevos, por debajo de 9:15.
- [ ] **P11.** Entregar `presentacion.pdf` (y el vídeo) por el Campus Virtual antes del 10-12-2026 a las 23:59.
- [ ] **P12.** Repasar `docs/uso-asistentes-ia.pdf`.
- [ ] **P13.** Casi resuelto: en los 300 documentos, los tokens indican una sola corrección de formato (informe 200298, lote 13). Si se quiere afirmar, que Héctor lo mire en su CSV de `output/` del lote 13.
- [ ] El día de la defensa: llegar 15 min antes, con el portátil cargado, Teams probado, el `.env` comprobado y la cuota sin gastar.
