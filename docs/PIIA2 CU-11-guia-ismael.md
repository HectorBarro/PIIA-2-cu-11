# Revisión automática de notas de gastos con IA

Guía paso a paso para el equipo que desarrolla el caso de uso «Sistema de procesamento documental mediante IA», propuesto por SDG Group.

Titor profesional: Adriano Pezzi Fernández (SDG Group). Pensada para un equipo de 3 o 4 personas con unas 80 horas de dedicación cada una.

EXPEDIENTE 0427\
Viaje Madrid, 3 justificantes

1 Clasificarchoice

2 Extraer camposJSON

3 Validar reglasPython

4 Señales de fraudenoul

5 Confianzap = 0,97

DECISIÓN?

AUTOMATIZAR

Contenido

1. [Objetivo](#objetivo)
2. [Decisiones tomadas](#decisiones)
3. [Arquitectura](#arquitectura)
4. [Taxonomía](#taxonomia)
5. [Datasets](#datos)
6. [Modelos](#modelos)
7. [Métricas](#metricas)
8. [Experimentos](#experimentos)
9. [Plan de trabajo](#plan)
10. [Herramienta](#app)
11. [Entregables](#entregables)
12. [Riesgos](#riesgos)
13. [Primera reunión](#reunion)

## 1Objetivo

Cuando una persona vuelve de un viaje de trabajo entrega una nota de gastos con tickets, facturas, billetes y justificantes del datáfono. Alguien tiene que comprobar que cada documento es válido, que los importes cuadran, que el gasto cumple la política de la empresa y que no hay nada manipulado. Es un trabajo repetitivo, caro y propenso a errores.

Vais a construir un sistema que haga esa revisión: **clasifica** cada documento, **extrae** sus campos, **valida** requisitos fiscales y de política, **detecta señales de fraude** y, lo más importante, **decide cuándo puede resolver solo y cuándo debe pasar el caso a una persona**. Lo presentaréis en una herramienta interactiva que demuestre la ganancia de eficiencia.

**Pregunta de investigación.** ¿Hasta qué punto un modelo de decisión tipada de la familia JEV, sin fine-tuning, clasifica y valida documentos de gastos con fiabilidad y calibración suficientes para automatizar una parte del flujo, comparado con un modelo generativo multimodal y con un clasificador supervisado clásico?

Vais a contrastar cuatro hipótesis. Formuladlas así en la memoria y decid al final si se confirman o no; un «no» bien argumentado vale tanto como un «sí».

- **H1.** En la clasificación del tipo de documento, JEV en zero-shot queda a menos de 5 puntos de F1 macro del mejor modelo generativo y es al menos 10 veces más rápido.
- **H2.** Sus probabilidades están lo bastante bien calibradas como para automatizar al menos el 60 % de los documentos con una precisión del 98 % o más.
- **H3.** Falla en las comprobaciones aritméticas y de fechas, de modo que las reglas deterministas son imprescindibles.
- **H4.** Un clasificador supervisado necesita más de 25 ejemplos etiquetados por clase para igualarlo.

### Qué entra y qué no

Entra: los documentos de una nota de gastos de un viaje nacional, en castellano y gallego, en foto de móvil, escaneo o PDF. No entra: contabilizar el gasto en un ERP, gastos en moneda extranjera, ni facturas de proveedores de compras. Si os sobra tiempo, la extensión natural es el IGIC canario o los documentos en inglés.

## 2Decisiones tomadas

Estas decisiones están ya tomadas para que no perdáis las primeras semanas debatiéndolas. Solo deberíais cambiarlas si SDG lo pide o si un bloqueo técnico lo obliga, y en ese caso documentad el motivo.

| Aspecto | Decisión | Motivo |
| --- | --- | --- |
| Caso de uso | Revisión de notas de gastos | Reúne en un único flujo las tareas generales (clasificación y extracción) y las específicas (validación normativa, fraude y generación de informes). Además hay datos públicos para cada pieza. |
| Modelo principal | JEV-27B-VL (System 1 para decidir, System 2 para extraer y redactar) | Un único motor da probabilidades calibradas en una sola pasada y además genera texto. Los pesos son abiertos (Apache-2.0) y se puede ejecutar en local. |
| Plan B del modelo | JEV-9B sobre texto OCR | Si en la semana 2 no hay una GPU de 80 GB disponible. |
| OCR | PaddleOCR-VL-1.6; Docling como alternativa | Es compacto (0,9B parámetros) y está entre los mejores en el benchmark OmniDocBench. |
| Comparativas | El VLM generativo de los endpoints de SDG, Qwen3-VL-8B, DiT fine-tuneado y TF-IDF con regresión logística | Cubren el prompting generativo, un modelo abierto local, el supervisado visual y el supervisado barato. |
| Taxonomía | 8 clases propias (sección 4) | Cabe en el rango nativo de JEV (hasta 16 opciones) y refleja decisiones reales de auditoría. |
| Reglas | Python determinista | Ni la aritmética ni la validación del NIF se dejan en manos de un modelo. |
| Interfaz | Streamlit | Es rápido de construir y suficiente para una demo con revisión humana. |
| Seguimiento de experimentos | Un fichero YAML por ejecución, con resultados en CSV y semillas fijas | Cualquier tabla de la memoria debe poder regenerarse con un solo comando. |

## 3Arquitectura del sistema

Cada documento pasa por estas etapas. Las marcadas como JEV son preguntas cerradas al System 1, las marcadas como S2 son generación de texto y las marcadas como regla son código determinista.

1. Ingesta y normalizaciónConvertid cada página del PDF a imagen y corregid la orientación. Empezad redimensionando a 896 px en el lado largo, y en el experimento E3 medid también 448 px. Calculad un hash perceptual de cada imagen para detectar duplicados.
2. Calidad JEVUsad `noul` para preguntar si el documento es legible y `score` para puntuar de 0 a 5 la calidad de la imagen. Si no es legible, se pide al empleado que repita la foto.
3. Clasificación JEVUna sola pregunta `choice` con las 8 clases de la sección 4, cada una con su descripción de «usar cuando». La clase decide qué esquema de extracción y qué reglas se aplican.
4. Extracción S2Salida JSON con un esquema por clase: emisor, NIF, número, fecha, base, tipo y cuota de IVA, total y líneas. Validad el JSON contra el esquema con pydantic; si no es válido, se reintenta una vez.
5. Validación regla JEVLas reglas comprueban la letra de control del NIF o CIF, que base + IVA = total (con una tolerancia de 0,01 €), que el tipo de IVA es válido, que la fecha cae dentro del viaje, los campos obligatorios según la clase y los límites de la política. JEV responde las preguntas semánticas que las reglas no pueden: si el gasto incluye alcohol, si parece un gasto personal o si el concepto encaja con el viaje.
6. Fraude JEV reglaCombina tres señales: `noul` sobre la imagen preguntando si ha sido manipulada, las incoherencias detectadas por las reglas y los duplicados encontrados por el hash, tanto dentro del expediente como entre expedientes.
7. DecisiónEl documento se aprueba automáticamente, se escala o se rechaza, según umbrales de confianza fijados *solo* con el conjunto de desarrollo. Lo que queda por debajo del umbral se reintenta con el System 2 razonando o con el VLM de SDG, y si sigue sin resolverse pasa a una persona.
8. Informe S2Para cada expediente se genera un informe de auditoría que justifica cada decisión y cita los campos y alertas que la motivaron.

### Cómo se llama a JEV

El servidor `serve_decide.py` del repositorio del modelo añade la ruta `POST /v1/decide` a vLLM. Recibe el tipo de pregunta, el contenido (texto e imágenes mezclados), la pregunta y las opciones, y devuelve una probabilidad por opción.

```
body = {
  "kind": "choice",
  "state": ["Justificante aportado: ", {"image": data_url}],
  "question": "¿Qué tipo de documento es?",
  "options": [
    "factura_completa: usar cuando identifica a emisor y destinatario con NIF y desglosa base e IVA",
    "factura_simplificada: usar cuando tiene NIF y número del emisor pero no datos del destinatario",
    # ... resto de clases de la sección 4
  ],
}
r = requests.post(f"{URL}/v1/decide", json=body).json()
probs = dict(zip(r["options"], r["probabilities"]))
```

**Dos detalles que os ahorrarán días.** Con el modelo VL hay que arrancar vLLM con `--max-num-seqs 8`; con lotes más grandes la ruta LoRA devuelve probabilidades erróneas sin dar ningún aviso. Si llamáis vosotros a `/v1/completions` en lugar de usar `/v1/decide`, pasad `top_k: 0` y `top_p: 1.0`, porque si no se truncan las probabilidades.

## 4Taxonomía de documentos

Son ocho clases. La descripción de cada una es la que irá en el prompt: según la ficha del modelo, añadir una línea de «usar cuando» que diga qué separa una opción de sus vecinas fue el único cambio de prompt que mejoró claramente la precisión. La misma tabla sirve como guía de anotación.

| Clase | Usar cuando… | ¿Justifica un gasto? |
| --- | --- | --- |
| `factura_completa` | identifica a emisor y destinatario con nombre y NIF, tiene número de factura y desglosa base imponible e IVA | Sí |
| `factura_simplificada` | tiene número y NIF del emisor pero no datos fiscales del destinatario | Sí, hasta el límite legal |
| `ticket_caja` | es un ticket de compra sin numeración de factura ni NIF del emisor visibles | Según la política |
| `justificante_tarjeta` | es el comprobante del datáfono, que solo muestra comercio, importe y tarjeta | No por sí solo |
| `billete_transporte` | es una tarjeta de embarque o un billete de tren, autobús o barco | Sí |
| `recibo_taxi_parking_peaje` | es un recibo de taxi, VTC, aparcamiento o peaje | Sí |
| `reserva_o_presupuesto` | es una confirmación de reserva, un presupuesto o una proforma que no acredita un pago | No |
| `otro_no_valido` | no encaja en ninguna clase anterior | No |

Los requisitos de factura completa y simplificada están en el Reglamento de facturación (Real Decreto 1619/2012). Leed los artículos de contenido obligatorio y de límites de la factura simplificada antes de escribir las reglas, y citadlos en la memoria. Si SDG trabaja con otra taxonomía, adoptad la suya y mantened este mismo formato de descripción.

## 5Datasets

Trabajaréis con tres capas de datos: benchmarks públicos para comparar con la literatura, un corpus propio en español que será el que decida los resultados, y los documentos reales de SDG en las condiciones que la empresa fije.

### Públicos

| Dataset | Para qué | Dónde | Notas |
| --- | --- | --- | --- |
| RVL-CDIP | E1: clasificación en 16 clases, que caben en el rango nativo de JEV | HF `aharley/rvl_cdip` | Usad una submuestra estratificada del test (100 por clase). Tiene ruido de etiquetas conocido: revisad a mano 300 documentos. |
| SROIE | Tickets y extracción de 4 campos | Kaggle / ICDAR 2019 | Es la base de Find it again! |
| CORD v2 | Tickets con campos detallados y líneas | HF `naver-clova-ix/cord-v2` | Indonesio e inglés; útil para probar la extracción. |
| XFUND (es) | Formularios en español | GitHub / HF | Para comprobar la extracción clave-valor en español. |
| Find it again! | E7: fraude (auténtico o falsificado) | L3i, Universidad de La Rochelle | 988 tickets con anotaciones de las falsificaciones. Incluye imagen y texto. |
| AIForge-Doc v2 y GPT4o-Receipt | E7 opcional: falsificaciones hechas con IA generativa | HF `Scam-AI` | Acceso con registro y licencia CC-BY-NC-SA 4.0. |

### Corpus propio: ES-Gastos

Es la pieza central del trabajo y la que más valor deja a SDG. Debe tener entre 400 y 600 documentos de las 8 clases, de cuatro procedencias:

- **Sintéticos con errores controlados (unos 250).** Facturas y tickets generados con plantillas HTML y Jinja2, renderizados a PDF y a imagen, y degradados para parecer fotos de móvil: perspectiva, sombra, desenfoque y JPEG de baja calidad. A cada documento se le inyectan errores conocidos (NIF con la letra de control mal, IVA incorrecto, total que no cuadra, falta un campo obligatorio, fecha fuera del viaje). Así tenéis una verdad exacta para medir la validación.
- **Reales del equipo (unos 100).** Tickets y billetes vuestros, fotografiados con vuestro consentimiento y anonimizando nombres, tarjetas y NIF de personas físicas.
- **Reales de SDG.** Lo que permitan las condiciones de uso, que se tratan siempre en la infraestructura autorizada.
- **Públicos reetiquetados.** Una muestra de SROIE y CORD etiquetada con vuestra taxonomía.

Para la anotación, dos personas etiquetan de forma independiente el 20 % del corpus y calculáis la kappa de Cohen. Si sale por debajo de 0,8, revisad las descripciones de clase y volved a anotar esa parte. Las discrepancias se resuelven por consenso y se documentan.

El corpus se divide en un 20 % de **desarrollo**, para ajustar prompts, resolución y umbrales, y un 80 % de **test**, que se congela el día que se crea y no se mira hasta los experimentos finales. Redactad una ficha del dataset (*datasheet*) con el origen, la licencia, la anonimización y la distribución de clases.

## 6Modelos

| Papel | Modelo | Uso |
| --- | --- | --- |
| Principal | `autotrust/JEV-27B-VL` | Recibe la imagen directamente. El System 1 se encarga de clasificar, validar semánticamente y detectar fraude; el System 2, de extraer y redactar el informe. |
| Texto | `autotrust/JEV-27B` o `JEV-9B` | Trabajan sobre el texto OCR. Sirven para comparar modalidades y como plan B si falta GPU. |
| Ligero (opcional) | `tasksource/modernbert-tasksource-jev` o NeoHorse-Jev-4B | Indican cuánto se pierde con un modelo diminuto que funciona en CPU o en una GPU modesta. |
| OCR | PaddleOCR-VL-1.6 o Docling | Convierten el documento a texto o markdown para los modelos de texto y para TF-IDF. |
| Generativo | VLM de los endpoints de SDG | Prompting con salida estructurada y la etiqueta restringida a un enum cerrado. |
| Generativo abierto | Qwen3-VL-8B-Instruct | La misma tarea con un modelo abierto local, para comparar en igualdad de condiciones. |
| Supervisado visual | `microsoft/dit-base-finetuned-rvlcdip` | Se evalúa directamente en E1 y se reentrena con N ejemplos por clase en E8. |
| Supervisado barato | TF-IDF con regresión logística sobre OCR | Es el suelo que cualquier propuesta debe superar. |

**Infraestructura.** JEV-27B-VL ocupa unos 54 GB y necesita una GPU de 80 GB o más, además de la versión de vLLM con la que se probó. Las opciones son, por orden de preferencia: la GPU de SDG, las GPUs del CESGA o una versión cuantizada. Si al final de la semana 2 no funciona, pasad a JEV-9B con OCR sin dudarlo y explicadlo en la memoria. Medir lo que realmente es desplegable también es un resultado.

**Las cifras de la ficha de JEV son autoinformadas y muy recientes.** Además, la ficha declara limitaciones que afectan de lleno a este caso: el corpus de entrenamiento está en inglés, las decisiones sobre imágenes son zero-shot y su calibración no se ha medido, y el modelo es poco fiable en aritmética, fechas y conteo. Tratad todo eso como hipótesis a verificar. Esa verificación es justamente vuestra aportación.

## 7Métricas

Ningún número va sin su intervalo de confianza. Usad *bootstrap* con 1000 remuestreos para obtener intervalos del 95 % y la prueba de McNemar para comparar dos modelos sobre los mismos documentos.

| Qué se mide | Métrica | Por qué |
| --- | --- | --- |
| Clasificación | F1 macro, F1 por clase y matriz de confusión | Las clases están desbalanceadas y no todos los errores cuestan lo mismo: confundir factura completa con simplificada no es igual que confundir billete con taxi. |
| Calibración | ECE con 15 intervalos, Brier y diagramas de fiabilidad | Para automatizar hay que poder fiarse de que un 0,95 significa realmente un 95 %. |
| Automatización selectiva | Curva cobertura-precisión y cobertura a una precisión del 98 % | Es la cifra que entiende un cliente: qué porcentaje de documentos se resuelve sin intervención humana con un error aceptable. |
| Preguntas sí/no y fraude | AUROC, AUPRC, y precisión y exhaustividad en el umbral elegido | El fraude es poco frecuente, y en ese caso la AUPRC es más informativa que la AUROC. |
| Robustez | Tasa de cambio de respuesta al permutar las opciones (5 órdenes) y caída de F1 con perturbaciones | Los modelos de decisión son sensibles al orden de las opciones. |
| Extracción | *Exact match* y F1 por campo tras normalizar fechas, importes y NIF | Un error en el importe invalida el documento, mientras que un error en el nombre del comercio suele ser menor. |
| Validación | Precisión y exhaustividad de cada tipo de alerta sobre los errores inyectados | Hay verdad exacta gracias a los documentos sintéticos. |
| Generativos | Tasa de salidas inválidas (etiqueta fuera del conjunto o JSON roto) | Es un coste que JEV no tiene, porque responde escogiendo entre las opciones dadas. |
| Operación | Latencia p50 y p95, documentos por segundo y coste por cada 1000 documentos (horas de GPU o precio de API) | Es el argumento de eficiencia que pide la propuesta. |
| Extremo a extremo | Porcentaje de expedientes resueltos sin intervención humana y número de errores críticos | Se considera **error crítico** aprobar automáticamente un documento falso o no válido. Debe tender a cero aunque eso reduzca la cobertura. |

## 8Experimentos

Son nueve experimentos. Los cinco primeros son obligatorios (E1, E2, E5, E6 y E9) y el resto se hace si da el tiempo. Cada uno tiene su configuración YAML y su script.

### E1Línea base en RVL-CDIP

Pregunta

¿Cómo se comparan todos los modelos en el benchmark estándar?

Montaje

1600 documentos del test, las 16 clases como opciones `choice` y todos los modelos de la sección 6.

Métricas

F1 macro, latencia y coste.

Ojo

Es probable que RVL-CDIP aparezca en el preentrenamiento de algún modelo. Por eso este experimento sitúa los resultados respecto a la literatura, pero no decide nada.

### E2Clasificación en ES-Gastos

Pregunta

¿Qué rendimiento hay en nuestro dominio y cuánto ayudan las descripciones de clase y el idioma del prompt?

Montaje

Un diseño 2 × 2: opciones solo con el nombre o con nombre y descripción, y opciones en castellano o en inglés. Se aplica a JEV y a los generativos.

Métricas

F1 macro y por clase, matriz de confusión y McNemar entre variantes.

Contrasta

H1

### E3Modalidad y resolución

Pregunta

¿Es mejor pasar la imagen, el texto OCR o ambos? ¿Cuánto se pierde al bajar la resolución?

Montaje

Tres entradas (imagen, OCR, imagen más OCR) combinadas con dos resoluciones (448 y 896 px).

Métricas

F1 macro, ECE y latencia.

### E4Robustez

Pregunta

¿Cambian las respuestas al reordenar las opciones o al degradar la imagen?

Montaje

Cinco permutaciones de opciones por documento, y cuatro perturbaciones: rotación de ±10°, desenfoque, JPEG con calidad 30 y perspectiva.

Métricas

Tasa de cambio de respuesta y caída de F1 por perturbación. Probad también como mitigación promediar las probabilidades de varias permutaciones.

### E5Calibración y automatización selectiva

Pregunta

¿Qué fracción se puede automatizar sin perder precisión?

Montaje

Se fija el umbral que da un 98 % de precisión en el conjunto de desarrollo y se aplica sin tocarlo al de test. En los generativos, la confianza se obtiene de los logprobs si el endpoint los da, o pidiendo una confianza verbal si no.

Métricas

ECE, Brier, diagramas de fiabilidad, curva cobertura-precisión y cobertura al 98 %.

Contrasta

H2

### E6Validación: dónde sirve el modelo y dónde no

Pregunta

¿Qué comprobaciones puede hacer JEV y cuáles deben hacer las reglas?

Montaje

Sobre los documentos sintéticos con errores inyectados, se compara `noul` («¿base más IVA es igual al total?», «¿la fecha está dentro del viaje?», «¿aparece el NIF del emisor?») frente a la extracción seguida de reglas. Se añaden además las preguntas que solo puede responder el modelo, como si el gasto incluye alcohol o si parece personal.

Métricas

Precisión y exhaustividad por tipo de comprobación.

Contrasta

H3. El resultado esperable es una tabla que diga, para cada comprobación, qué herramienta usar.

### E7Detección de fraude

Pregunta

¿Detecta JEV la manipulación a partir de la imagen? ¿Aporta algo combinarlo con las reglas?

Montaje

Sobre Find it again!, se prueba `noul` con la imagen, `noul` con el texto, las reglas de coherencia y una regresión logística que combine las tres señales. Opcionalmente, se repite con AIForge-Doc.

Métricas

AUROC, AUPRC y exhaustividad con un 5 % de falsos positivos.

### E8Curva de aprendizaje del supervisado

Pregunta

¿Cuántos ejemplos etiquetados hacen falta para igualar al zero-shot?

Montaje

DiT y TF-IDF reentrenados con 5, 10, 25, 50 y 100 ejemplos por clase, con 3 semillas cada uno.

Métricas

F1 macro frente a N, con intervalos, marcando el punto de cruce con JEV.

Contrasta

H4. Es la gráfica más vistosa para la defensa.

### E9Extremo a extremo con escalado

Pregunta

¿Cuánto trabajo humano se ahorra en un expediente real y a qué coste?

Montaje

Se simulan entre 50 y 100 expedientes de 3 a 8 documentos, y se comparan tres políticas: solo System 1, System 1 escalando al System 2 o al VLM de SDG por debajo del umbral, y el modelo generativo para todo.

Métricas

Porcentaje de expedientes sin intervención humana, errores críticos, latencia por expediente y coste por cada 1000 expedientes.

## 9Plan de trabajo

Con 4 personas y unas 80 horas cada una hay alrededor de 320 horas en total. Repartid cuatro roles, aunque todo el equipo anota datos y todo el equipo escribe la memoria:

- **A**: datos y anotación.
- **B**: modelos y despliegue.
- **C**: validación y fraude.
- **D**: evaluación e interfaz.

Si sois 3, D asume también la parte de interfaz de C, y E3, E4, E7 y E8 pasan a ser opcionales.

F020 h

### Arranque

Primera reunión con SDG (ver sección 13), creación del repositorio con su estructura, entorno reproducible y lectura de las fichas de JEV y del Reglamento de facturación.

**Hito:** condiciones de uso de los datos por escrito y GPU confirmada.

F170 h

### Datos

Descarga de los datasets públicos, generador de documentos sintéticos con errores inyectados, fotografía y anonimización de los documentos propios, anotación con doble etiquetado y kappa, división en desarrollo y test, y ficha del dataset.

**Hito:** ES-Gastos congelado.

F250 h

### Infraestructura y líneas base

Puesta en marcha de vLLM con JEV, OCR, cliente para los endpoints de SDG, DiT y TF-IDF. Arnés de evaluación común: misma entrada, misma salida y métricas con intervalos.

**Hito:** E1 terminado.

F360 h

### Pipeline

Las ocho etapas de la sección 3: esquemas pydantic, reglas con tests unitarios (cada regla con al menos un caso que pasa y otro que falla), preguntas semánticas, detección de duplicados y lógica de decisión.

**Hito:** un expediente procesado de principio a fin.

F460 h

### Experimentos

De E2 a E9 según la prioridad. Las tablas y las figuras se generan desde los CSV con un único script.

**Hito:** tabla de resultados completa, con las hipótesis confirmadas o refutadas.

F530 h

### Herramienta

La aplicación de Streamlit descrita en la sección 10.

**Hito:** demo ensayada con SDG.

F630 h

### Memoria y defensa

Redacción de la memoria, análisis de errores con ejemplos concretos y presentación.

## 10La herramienta interactiva

Tres pantallas en Streamlit:

- **Procesar expediente.** Se suben los justificantes y para cada uno se ve la imagen, la clase con su probabilidad, los campos extraídos, las alertas explicadas y la decisión. La persona revisora puede corregir cualquier campo o decisión, y la corrección queda registrada.
- **Evaluación.** Se elige el conjunto de datos, el modelo y la configuración del prompt, y se muestran las métricas, la matriz de confusión, el diagrama de fiabilidad y una galería de errores con la probabilidad de cada opción.
- **Clase nueva en directo.** Se escribe una clase nueva con su descripción (por ejemplo, «albarán» o «factura de hotel») y se reclasifica una carpeta de documentos sin reentrenar nada. Es la demostración directa de lo que promete la propuesta.

## 11Entregables

- Un repositorio reproducible: un README con instrucciones, las configuraciones YAML de cada experimento y un único comando que regenere todas las tablas y figuras.
- El corpus ES-Gastos con su ficha. La parte que se puede publicar son los sintéticos y los públicos reetiquetados; la parte de SDG se queda donde SDG indique.
- El arnés de evaluación como módulo independiente, reutilizable por SDG con otros modelos.
- La herramienta Streamlit.
- La memoria, que debe incluir objetivo, estado del arte, datos, método, resultados por hipótesis, análisis de errores, limitaciones y aspectos éticos y legales.
- La presentación con demo en directo.

## 12Riesgos y cómo evitarlos

| Riesgo | Prevención |
| --- | --- |
| Ajustar los prompts o los umbrales mirando el test | El test se congela en F1. Todo ajuste se hace con el conjunto de desarrollo y se deja constancia en los YAML. |
| Contaminación del benchmark (RVL-CDIP visto en el preentrenamiento) | Las conclusiones se sacan de ES-Gastos. |
| Manejo indebido de los datos reales | Nunca salen de la infraestructura autorizada ni se envían a APIs externas. Anonimizad nombres, tarjetas y NIF de personas físicas, y aplicad el RGPD. |
| La GPU no está disponible | Plan B en la semana 2: JEV-9B sobre OCR o una versión cuantizada. |
| Probabilidades corruptas en vLLM | Usad `--max-num-seqs 8` y comprobad 20 decisiones de referencia tras cada despliegue. |
| Fiarse de las cifras de la ficha del modelo | Tratadlas como hipótesis. Cada afirmación de la memoria debe salir de vuestras propias mediciones. |
| Fraude desbalanceado | Reportad la AUPRC y la exhaustividad a una tasa fija de falsos positivos, no solo la accuracy. |
| Alcance que crece sin control | Los cinco experimentos obligatorios van primero. Cualquier extensión se negocia con el tutor. |

## 13Preguntas para la primera reunión con SDG

1. ¿Qué tipos de documento aparecen realmente y en qué proporción? ¿Encaja la taxonomía de la sección 4?
2. ¿Cuántos documentos reales vamos a recibir y en qué condiciones? ¿Podemos guardarlos, dónde, y quién puede verlos?
3. ¿Qué modelos hay detrás de los endpoints? ¿Devuelven logprobs? ¿Tienen límites de uso?
4. ¿Podemos ejecutar modelos abiertos en vuestra infraestructura, con una GPU de 80 GB?
5. ¿Qué política de gastos de ejemplo podemos usar para las reglas?
6. Para SDG, ¿qué sería un éxito: un porcentaje de automatización, un coste por documento, una demo para clientes?

Guía de trabajo para el alumnado. Las decisiones técnicas pueden ajustarse con el tutor profesional y el profesorado responsable; cualquier cambio debe quedar documentado en la memoria.