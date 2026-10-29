"""Puntos de conexión entre la interfaz y los servicios de procesamiento."""

from typing import TypedDict


class ResultadoProcesamiento(TypedDict):
    """Resultado esperado por la interfaz para un documento procesado."""

    document_type: str
    classification_confidence: float | None
    processing_seconds: float | None
    entities: dict[str, object]
    annotated_image: bytes | None


class IntegracionPendienteError(RuntimeError):
    """Indica que todavía no se ha conectado un servicio de backend."""


def procesar_documento(imagen: bytes) -> ResultadoProcesamiento:
    """Clasifica y extrae datos del documento, devolviendo también su imagen anotada."""
    raise IntegracionPendienteError(
        "El servicio de clasificación y extracción todavía no está conectado."
    )


def responder_pregunta(
    imagen: bytes,
    pregunta: str,
    resultado: ResultadoProcesamiento | None,
) -> str:
    """Responde una pregunta en lenguaje natural sobre el documento."""
    raise IntegracionPendienteError(
        "El servicio de preguntas al LLM todavía no está conectado."
    )
