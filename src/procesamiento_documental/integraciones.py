"""Puntos de conexión entre la interfaz y los servicios de procesamiento."""

import json
from functools import lru_cache
from typing import Literal, TypedDict

from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.ingesta import image_to_data_url
from procesamiento_documental.pipeline import process_document
from procesamiento_documental.prompts import DOCUMENT_TYPES
from procesamiento_documental.validacion import ValidationResult


class ResultadoProcesamiento(TypedDict):
    """Resultado de procesar un documento, también cuando el modelo falla.

    `document_type` es `None` si falló la clasificación. `entities` es el JSON de
    la extracción aunque no cumpla el esquema, o `None` si no hubo validación.
    `processing_seconds` suma las latencias de las dos llamadas, o es `None` si
    alguna falló. `additional_fields` guarda los campos pedidos bajo demanda,
    separados del esquema.
    """

    document_type: str | None
    processing_seconds: float | None
    entities: dict[str, object] | None
    validation: ValidationResult | None
    classification: ModelResponse | None
    extraction: ModelResponse | None
    error: str | None
    error_stage: str | None
    additional_fields: dict[str, object]


class EvidenciaPregunta(TypedDict):
    """Campo del JSON que respalda una respuesta."""

    source: Literal["entities", "additional_fields", "metadata"]
    field: str
    value: object


class ResultadoPregunta(TypedDict):
    """Respuesta conversacional y sus campos de respaldo."""

    status: Literal["answered", "missing", "clarification", "out_of_scope"]
    answer: str
    evidence: list[EvidenciaPregunta]


class IntegracionPendienteError(RuntimeError):
    """Indica que todavía no se ha conectado un servicio de backend."""


class ErrorProcesamiento(RuntimeError):
    """Error de una etapa del procesamiento que la interfaz puede mostrar."""

    def __init__(self, etapa: str, detalle: str) -> None:
        self.etapa = etapa
        super().__init__(f"Error en {etapa}: {detalle}")


_MISSING = object()
_MISSING_ANSWER = (
    "No encuentro un valor para el campo solicitado. ¿Puedes confirmar el campo "
    "o concretar qué dato buscas?"
)
_OUT_OF_SCOPE_ANSWER = (
    "Solo puedo responder preguntas relacionadas con el documento cargado."
)


@lru_cache(maxsize=1)
def _model_client() -> ModelClient:
    """Reutiliza el cliente de Groq durante la vida del proceso de Streamlit."""
    try:
        return ModelClient.from_env()
    except RuntimeError as error:
        raise ErrorProcesamiento("configuración", str(error)) from error


def procesar_documento(client: ModelClient, imagen: bytes) -> ResultadoProcesamiento:
    """Clasifica la imagen, extrae sus entidades y valida el JSON.

    Un fallo del modelo no lanza excepción: queda en `error` y `error_stage`
    (`classification` o `extraction`). Solo una imagen que no es JPEG ni PNG lanza
    `ErrorProcesamiento`.
    """
    try:
        image_data_url = image_to_data_url(imagen)
    except ValueError as error:
        raise ErrorProcesamiento("imagen", str(error)) from error

    result = process_document(client, image_data_url)
    processing_seconds = None
    if result.classification and result.extraction:
        processing_seconds = (
            result.classification.latency_s + result.extraction.latency_s
        )
    return {
        "document_type": result.document_type,
        "processing_seconds": processing_seconds,
        "entities": result.validation.data if result.validation else None,
        "validation": result.validation,
        "classification": result.classification,
        "extraction": result.extraction,
        "error": result.error,
        "error_stage": result.error_stage,
        "additional_fields": {},
    }


def responder_pregunta(
    pregunta: str,
    resultado: ResultadoProcesamiento | None,
    historial: list[dict[str, object]] | None = None,
) -> ResultadoPregunta:
    """Resuelve la pregunta contra el JSON y responde con sus valores."""
    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ErrorProcesamiento("consulta", "Escribe una pregunta.")
    context = _question_context(resultado)
    client = _model_client()
    try:
        response = client.answer_question(context, pregunta, historial)
    except ModelError as error:
        raise ErrorProcesamiento("consulta", str(error)) from error

    try:
        response_data = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            "consulta", "Groq no devolvió una respuesta JSON válida."
        ) from error
    return _validate_question_response(response_data, context)


def responder_preguntas(
    preguntas: list[dict[str, str]],
    resultado: ResultadoProcesamiento | None,
    *,
    model_client: ModelClient | None = None,
) -> list[dict[str, object]]:
    """Responde un lote independiente de preguntas con una llamada al modelo."""
    if not preguntas:
        raise ErrorProcesamiento("consulta", "El lote debe incluir preguntas.")
    if any(
        not isinstance(question, dict)
        or not isinstance(question.get("id"), str)
        or not question["id"].strip()
        or not isinstance(question.get("question"), str)
        or not question["question"].strip()
        for question in preguntas
    ):
        raise ErrorProcesamiento("consulta", "El lote contiene una pregunta inválida.")
    question_ids = [question["id"] for question in preguntas]
    if len(set(question_ids)) != len(question_ids):
        raise ErrorProcesamiento("consulta", "Los ids del lote deben ser únicos.")

    context = _question_context(resultado)
    client = model_client or _model_client()
    try:
        response = client.answer_questions(context, preguntas)
    except ModelError as error:
        raise ErrorProcesamiento("consulta", str(error)) from error

    try:
        response_data = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            "consulta", "Groq no devolvió una respuesta JSON válida."
        ) from error
    if (
        not isinstance(response_data, dict)
        or not isinstance(response_data.get("answers"), list)
        or len(response_data["answers"]) != len(preguntas)
    ):
        raise ErrorProcesamiento(
            "consulta", "La respuesta por lotes de Groq no tiene el formato esperado."
        )

    answers_by_id = {}
    for answer in response_data["answers"]:
        if not isinstance(answer, dict) or not isinstance(answer.get("id"), str):
            raise ErrorProcesamiento(
                "consulta",
                "La respuesta por lotes de Groq no tiene el formato esperado.",
            )
        answer_id = answer["id"]
        if answer_id in answers_by_id:
            raise ErrorProcesamiento(
                "consulta", "Groq devolvió ids de pregunta duplicados."
            )
        answers_by_id[answer_id] = answer

    if set(answers_by_id) != set(question_ids):
        raise ErrorProcesamiento(
            "consulta", "Groq no devolvió una respuesta para cada pregunta del lote."
        )
    return [
        {
            "id": question["id"],
            **_validate_question_response(answers_by_id[question["id"]], context),
        }
        for question in preguntas
    ]


def extraer_campo_adicional(
    imagen: bytes,
    nombre_campo: str,
    resultado: ResultadoProcesamiento | None,
) -> dict[str, str]:
    """Extrae un campo visible en la imagen, separado del esquema original."""
    field_name = nombre_campo.strip()
    if not field_name:
        raise ErrorProcesamiento(
            "extracción de campo adicional", "Escribe el nombre del campo."
        )
    if (
        not isinstance(resultado, dict)
        or resultado.get("document_type") not in DOCUMENT_TYPES
    ):
        raise ErrorProcesamiento(
            "extracción de campo adicional",
            "Procesa correctamente el documento antes de solicitar campos.",
        )
    try:
        image_data_url = image_to_data_url(imagen)
    except ValueError as error:
        raise ErrorProcesamiento("imagen", str(error)) from error

    client = _model_client()
    try:
        response = client.extract_additional_field(
            resultado["document_type"], image_data_url, field_name
        )
    except ModelError as error:
        raise ErrorProcesamiento("extracción de campo adicional", str(error)) from error

    try:
        response_data = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            "extracción de campo adicional",
            "Groq no devolvió una respuesta JSON válida.",
        ) from error
    if (
        not isinstance(response_data, dict)
        or not isinstance(response_data.get("found"), bool)
        or (
            response_data.get("value") is not None
            and not isinstance(response_data.get("value"), str)
        )
    ):
        raise ErrorProcesamiento(
            "extracción de campo adicional",
            "La respuesta de Groq no tiene el formato esperado.",
        )
    value = response_data.get("value")
    if not response_data["found"] or not isinstance(value, str) or not value.strip():
        raise ErrorProcesamiento(
            "extracción de campo adicional",
            f"No se encontró el campo {field_name!r} en el documento.",
        )
    return {field_name: value}


def _question_context(
    resultado: ResultadoProcesamiento | None,
) -> dict[str, object]:
    if (
        not isinstance(resultado, dict)
        or not isinstance(resultado.get("entities"), dict)
        or resultado.get("document_type") not in DOCUMENT_TYPES
    ):
        raise ErrorProcesamiento(
            "consulta", "Procesa correctamente el documento antes de consultarlo."
        )
    return {
        "document_type": resultado["document_type"],
        "entities": resultado["entities"],
        "additional_fields": resultado.get("additional_fields", {}),
    }


def _validate_question_response(
    response_data: object, context: dict[str, object]
) -> ResultadoPregunta:
    if not isinstance(response_data, dict):
        raise ErrorProcesamiento(
            "consulta", "La respuesta de Groq no tiene el formato esperado."
        )

    action = response_data.get("action")
    raw_fields = response_data.get("fields")
    legacy_response = action is None
    if action is None:
        legacy_status = response_data.get("status")
        if legacy_status == "out_of_scope":
            return {
                "status": "out_of_scope",
                "answer": _OUT_OF_SCOPE_ANSWER,
                "evidence": [],
            }
        if legacy_status == "missing":
            return {
                "status": "missing",
                "answer": _MISSING_ANSWER,
                "evidence": [],
            }
        if legacy_status == "answered":
            action = "lookup"
            raw_fields = response_data.get("evidence")

    if (
        not isinstance(action, str)
        or action not in {"lookup", "clarify", "out_of_scope"}
        or not isinstance(raw_fields, list)
    ):
        raise ErrorProcesamiento(
            "consulta", "La respuesta de Groq no tiene el formato esperado."
        )
    if action == "out_of_scope":
        return {
            "status": "out_of_scope",
            "answer": _OUT_OF_SCOPE_ANSWER,
            "evidence": [],
        }

    evidence: list[EvidenciaPregunta] = []
    unresolved_fields: list[tuple[str, str]] = []
    for item in raw_fields:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("source"), str)
            or item["source"] not in {"entities", "additional_fields", "metadata"}
            or not isinstance(item.get("field"), str)
            or not item["field"].strip()
        ):
            return {
                "status": "missing",
                "answer": _MISSING_ANSWER,
                "evidence": [],
            }
        source = item["source"]
        field = item["field"]
        value = _context_value(context, source, field)
        if value is _MISSING and source == "entities" and "." not in field:
            matching_paths = _entity_paths(context["entities"], field)
            if len(matching_paths) > 1:
                return {
                    "status": "clarification",
                    "answer": _clarification_answer(
                        [("entities", path) for path in matching_paths]
                    ),
                    "evidence": [],
                }
            if matching_paths:
                field = matching_paths[0]
                value = _context_value(context, source, field)
        if (
            value is _MISSING
            or value is None
            or (isinstance(value, str) and not value.strip())
            or value == []
            or value == {}
        ):
            unresolved_fields.append((source, field))
            continue
        evidence.append({"source": source, "field": field, "value": value})

    if action == "clarify":
        return {
            "status": "clarification",
            "answer": _clarification_answer(
                [(item["source"], item["field"]) for item in evidence]
            ),
            "evidence": [],
        }
    if unresolved_fields:
        return {
            "status": "missing",
            "answer": _missing_field_answer(unresolved_fields),
            "evidence": [],
        }
    if not evidence:
        return {
            "status": "clarification",
            "answer": _clarification_answer([]),
            "evidence": [],
        }
    return {
        "status": "answered",
        "answer": _format_answer(evidence, conversational=not legacy_response),
        "evidence": evidence,
    }


def _clarification_answer(fields: list[tuple[str, str]]) -> str:
    if not fields:
        return (
            "¿Qué dato concreto quieres consultar? Por ejemplo, el nombre del "
            "hospital está en `hospital.name`."
        )
    suggestions = ", ".join(
        f"`{_field_path(source, field)}`" for source, field in fields[:3]
    )
    if len(fields) == 1:
        return f"¿Te refieres al campo {suggestions}?"
    return f"¿Te refieres a alguno de estos campos: {suggestions}?"


def _missing_field_answer(fields: list[tuple[str, str]]) -> str:
    suggestions = ", ".join(
        f"`{_field_path(source, field)}`" for source, field in fields[:3]
    )
    return (
        f"Ese dato no aparece en los datos extraídos para {suggestions}. "
        "¿Te referías a ese campo o buscas otro dato?"
    )


def _field_path(source: str, field: str) -> str:
    if source == "entities":
        return field
    return f"{source}.{field}"


def _format_answer(evidence: list[EvidenciaPregunta], *, conversational: bool) -> str:
    if len(evidence) == 1:
        item = evidence[0]
        value = _format_value(item["value"])
        if not conversational:
            return value
        path = _field_path(item["source"], item["field"])
        return f"El valor de `{path}` es {value}."
    values = "; ".join(
        f"`{_field_path(item['source'], item['field'])}`: "
        f"{_format_value(item['value'])}"
        for item in evidence
    )
    return f"Los valores consultados son: {values}."


def _format_value(value: object) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _context_value(context: dict[str, object], source: str, field: str) -> object:
    """Resuelve una ruta citada por el modelo dentro del JSON entregado."""
    if source == "metadata":
        if field == "document_type":
            return context.get(field, _MISSING)
        return _MISSING
    if source == "additional_fields":
        additional_fields = context.get("additional_fields")
        if isinstance(additional_fields, dict):
            return additional_fields.get(field, _MISSING)
        return _MISSING

    value: object = context.get("entities", _MISSING)
    for part in field.split("."):
        if isinstance(value, dict):
            value = value.get(part, _MISSING)
        elif isinstance(value, list) and part.isdecimal():
            index = int(part)
            value = value[index] if index < len(value) else _MISSING
        else:
            return _MISSING
        if value is _MISSING:
            return _MISSING
    return value


def _entity_paths(value: object, field_name: str, prefix: str = "") -> list[str]:
    """Busca rutas de entidades cuyo nombre de clave coincide exactamente."""
    paths = []
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            if key == field_name:
                paths.append(path)
            paths.extend(_entity_paths(child, field_name, path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            path = f"{prefix}.{index}" if prefix else str(index)
            paths.extend(_entity_paths(child, field_name, path))
    return paths
