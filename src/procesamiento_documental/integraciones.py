"""Puntos de conexión entre la interfaz y los servicios de procesamiento."""

from functools import lru_cache
from time import perf_counter
from typing import TypedDict

from procesamiento_documental.cliente import ModelClient, ModelError
from procesamiento_documental.ingesta import image_to_data_url
from procesamiento_documental.validacion import validate_extraction


class ResultadoProcesamiento(TypedDict):
    """Resultado esperado por la interfaz para un documento procesado."""

    document_type: str
    classification_confidence: float | None
    processing_seconds: float | None
    entities: dict[str, object]
    annotated_image: bytes | None
    json_valid: bool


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
        "entities": validation.data,
        "annotated_image": None,
        "json_valid": validation.is_valid,
    }


def responder_pregunta(
    imagen: bytes,
    pregunta: str,
    resultado: ResultadoProcesamiento | None,
) -> str:
    """Responde una pregunta en lenguaje natural sobre el documento."""
    raise IntegracionPendienteError(
        "El servicio de preguntas al LLM todavía no está conectado."
    )
