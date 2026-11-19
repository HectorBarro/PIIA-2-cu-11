"""Tubería de un documento: clasificación, extracción y validación, en serie."""

from dataclasses import dataclass
from typing import Final

from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.validacion import ValidationResult, validate_extraction

STAGE_CLASSIFICATION: Final = "classification"
STAGE_EXTRACTION: Final = "extraction"


@dataclass(frozen=True)
class DocumentResult:
    """Resultado de procesar una imagen, también cuando el modelo falla.

    Una respuesta o la validación valen `None` si su llamada no se hizo o falló; en
    ese caso `error` y `error_stage` dicen qué pasó y en qué etapa. Una extracción
    que no cumple el esquema no es un error: queda en `validation`.
    `failed_generation` es el texto que Groq rechazó, si lo envió. `attempts` suma
    las llamadas de las dos etapas, incluidas las de la que falló. `error_kind`,
    `error_status_code` y `error_code` son los de `ModelError`.
    """

    document_type: str | None
    classification: ModelResponse | None
    extraction: ModelResponse | None
    validation: ValidationResult | None
    error: str | None
    error_stage: str | None
    failed_generation: str | None
    attempts: int
    error_kind: str | None = None
    error_status_code: int | None = None
    error_code: str | None = None


def process_document(client: ModelClient, image_data_url: str) -> DocumentResult:
    """Clasifica la imagen y extrae sus entidades con el esquema del tipo obtenido.

    Ningún fallo del modelo sale como excepción. Si la clasificación falla, no se
    hace la extracción.
    """
    try:
        document_type, classification = client.classify(image_data_url)
    except ModelError as error:
        return DocumentResult(
            document_type=None,
            classification=None,
            extraction=None,
            validation=None,
            error=str(error),
            error_stage=STAGE_CLASSIFICATION,
            failed_generation=error.failed_generation,
            attempts=error.attempts,
            error_kind=error.kind,
            error_status_code=error.status_code,
            error_code=error.error_code,
        )

    try:
        extraction = client.extract(document_type, image_data_url)
    except ModelError as error:
        return DocumentResult(
            document_type=document_type,
            classification=classification,
            extraction=None,
            validation=None,
            error=str(error),
            error_stage=STAGE_EXTRACTION,
            failed_generation=error.failed_generation,
            attempts=classification.attempts + error.attempts,
            error_kind=error.kind,
            error_status_code=error.status_code,
            error_code=error.error_code,
        )

    return DocumentResult(
        document_type=document_type,
        classification=classification,
        extraction=extraction,
        validation=validate_extraction(document_type, extraction.content),
        error=None,
        error_stage=None,
        failed_generation=None,
        attempts=classification.attempts + extraction.attempts,
    )
