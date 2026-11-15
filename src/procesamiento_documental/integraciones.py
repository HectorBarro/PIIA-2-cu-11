"""Puntos de conexión entre la interfaz y los servicios de procesamiento."""

import json
from functools import lru_cache
from typing import Literal, NotRequired, TypedDict

from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.ingesta import image_to_data_url
from procesamiento_documental.pipeline import process_document
from procesamiento_documental.prompts import DOCUMENT_TYPES
from procesamiento_documental.revision import EntityChange, entity_changes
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
    """Campo del JSON que respalda una respuesta.

    `changes` solo está si una persona corrigió el campo, uno que lo contiene o
    uno contenido en él: son esos cambios, con el valor que extrajo el modelo.
    """

    source: Literal["entities", "additional_fields", "metadata"]
    field: str
    value: object
    changes: NotRequired[list[EntityChange]]


class ResultadoPregunta(TypedDict):
    """Respuesta conversacional y sus campos de respaldo."""

    status: Literal["answered", "missing", "out_of_scope"]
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
    "Ese dato no aparece en el documento. Reformula la pregunta usando un campo "
    "que figure en el documento."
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
    entidades_validadas: dict[str, object] | None = None,
) -> ResultadoPregunta:
    """Responde usando exclusivamente las entidades JSON y cita sus campos.

    Con `entidades_validadas`, el JSON que una persona ha dado por bueno,
    responde con él en lugar del que extrajo el modelo. El modelo recibe además
    los cambios entre los dos, y cada evidencia lleva los que la afectan.
    """
    if not pregunta.strip():
        raise ErrorProcesamiento("consulta", "Escribe una pregunta.")
    if (
        not isinstance(resultado, dict)
        or not isinstance(resultado.get("entities"), dict)
        or resultado.get("document_type") not in DOCUMENT_TYPES
    ):
        raise ErrorProcesamiento(
            "consulta", "Procesa correctamente el documento antes de consultarlo."
        )

    context = {
        "document_type": resultado["document_type"],
        "entities": resultado["entities"],
        "additional_fields": resultado.get("additional_fields", {}),
    }
    changes: list[EntityChange] = []
    if entidades_validadas is not None:
        changes = entity_changes(resultado["entities"], entidades_validadas)
        context["entities"] = entidades_validadas
        context["changes"] = changes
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
    if not isinstance(response_data, dict):
        raise ErrorProcesamiento(
            "consulta", "La respuesta de Groq no tiene el formato esperado."
        )
    status = response_data.get("status")
    if (
        not isinstance(status, str)
        or status not in {"answered", "missing", "out_of_scope"}
        or not isinstance(response_data.get("answer"), str)
        or not isinstance(response_data.get("evidence"), list)
    ):
        raise ErrorProcesamiento(
            "consulta", "La respuesta de Groq no tiene el formato esperado."
        )

    if status == "missing":
        return {
            "status": "missing",
            "answer": _MISSING_ANSWER,
            "evidence": [],
        }
    if status == "out_of_scope":
        return {
            "status": "out_of_scope",
            "answer": _OUT_OF_SCOPE_ANSWER,
            "evidence": [],
        }

    evidence = []
    for item in response_data["evidence"]:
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
        if (
            value is _MISSING
            or value is None
            or value == ""
            or value == []
            or value == {}
        ):
            return {
                "status": "missing",
                "answer": _MISSING_ANSWER,
                "evidence": [],
            }
        evidence_item: EvidenciaPregunta = {
            "source": source,
            "field": field,
            "value": value,
        }
        related_changes = (
            _related_changes(changes, field) if source == "entities" else []
        )
        if related_changes:
            evidence_item["changes"] = related_changes
        evidence.append(evidence_item)

    answer = response_data["answer"].strip()
    if not answer or not evidence:
        return {
            "status": "missing",
            "answer": _MISSING_ANSWER,
            "evidence": [],
        }
    return {"status": "answered", "answer": answer, "evidence": evidence}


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


def _related_changes(changes: list[EntityChange], field: str) -> list[EntityChange]:
    """Cambios en el campo citado, en uno que lo contiene o en uno contenido en él."""
    return [
        change
        for change in changes
        if _is_inside(field, change["field"]) or _is_inside(change["field"], field)
    ]


def _is_inside(field: str, parent: str) -> bool:
    return field == parent or field.startswith(f"{parent}.")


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
