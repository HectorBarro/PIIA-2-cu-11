"""Puntos de conexión entre la interfaz y los servicios de procesamiento."""

from functools import lru_cache
from time import perf_counter
from typing import Literal, TypedDict

from procesamiento_documental.cliente import ModelClient, ModelError
from procesamiento_documental.ingesta import image_to_data_url
<<<<<<< HEAD
from procesamiento_documental.validacion import validate_extraction
=======
from procesamiento_documental.prompts import DOCUMENT_TYPES
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76


class ResultadoProcesamiento(TypedDict):
    """Resultado esperado por la interfaz para un documento procesado."""

    document_type: str
    classification_confidence: float | None
    processing_seconds: float | None
    entities: dict[str, object]
    additional_fields: dict[str, object]
    annotated_image: bytes | None
    json_valid: bool


class EvidenciaPregunta(TypedDict):
    """Campo del JSON que respalda una respuesta."""

    source: Literal["entities", "additional_fields", "metadata"]
    field: str
    value: object


class ResultadoPregunta(TypedDict):
    """Respuesta conversacional y sus campos de respaldo."""

    status: Literal["answered", "missing", "out_of_scope"]
    answer: str
    evidence: list[EvidenciaPregunta]


class IntegracionPendienteError(RuntimeError):
    """Indica que todavía no se ha conectado un servicio de backend."""


class ErrorProcesamiento(RuntimeError):
    """Error de una etapa del procesamiento que la interfaz puede mostrar."""

    def __init__(
        self,
        etapa: str,
        detalle: str,
        *,
        document_type: str | None = None,
        processing_seconds: float | None = None,
        json_valid: bool | None = None,
        error_kind: str | None = None,
    ) -> None:
        self.etapa = etapa
        self.document_type = document_type
        self.processing_seconds = processing_seconds
        self.json_valid = json_valid
        self.error_kind = error_kind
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


def procesar_documento(imagen: bytes) -> ResultadoProcesamiento:
    """Clasifica la imagen y extrae sus entidades con el modelo configurado."""
    try:
        image_data_url = image_to_data_url(imagen)
    except ValueError as error:
        raise ErrorProcesamiento("imagen", str(error)) from error

    client = _model_client()
    started_at = perf_counter()
    try:
        document_type, _ = client.classify(image_data_url)
    except ModelError as error:
        raise ErrorProcesamiento(
            "clasificación",
            str(error),
            processing_seconds=perf_counter() - started_at,
            error_kind=error.kind,
        ) from error

    try:
        extraction = client.extract(document_type, image_data_url)
    except ModelError as error:
        raise ErrorProcesamiento(
            "extracción",
            str(error),
            document_type=document_type,
            processing_seconds=perf_counter() - started_at,
            json_valid=False if error.failed_generation is not None else None,
            error_kind=error.kind,
        ) from error

    validation = validate_extraction(document_type, extraction.content)
    if validation.data is None:
        raise ErrorProcesamiento(
            "extracción",
            "Groq no devolvió un objeto JSON válido.",
            document_type=document_type,
            processing_seconds=perf_counter() - started_at,
            json_valid=False,
            error_kind="json",
        )

    return {
        "document_type": document_type,
        "classification_confidence": None,
        "processing_seconds": perf_counter() - started_at,
<<<<<<< HEAD
        "entities": validation.data,
=======
        "entities": entities,
        "additional_fields": {},
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76
        "annotated_image": None,
        "json_valid": validation.is_valid,
    }


def responder_pregunta(
    pregunta: str,
    resultado: ResultadoProcesamiento | None,
    historial: list[dict[str, object]] | None = None,
) -> ResultadoPregunta:
    """Responde usando exclusivamente las entidades JSON y cita sus campos."""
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
        evidence.append({"source": source, "field": field, "value": value})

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
