"""Tubería de un documento: clasificación, extracción y validación, en serie."""

from dataclasses import dataclass, replace
from typing import Final

from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.prompts import DOCUMENT_TYPE_DISCHARGE_SUMMARY
from procesamiento_documental.validacion import ValidationResult, validate_extraction

STAGE_CLASSIFICATION: Final = "classification"
STAGE_EXTRACTION: Final = "extraction"
# Procedimientos del dataset con una coma en el nombre. En los informes de alta los
# procedimientos van en una frase separados por comas, y sin esta lista no se sabe
# si «Office Visit, Est Patient» es uno o dos.
PROCEDURES_WITH_COMMA: Final = frozenset(
    {
        "Office Visit, Est Patient",
        "Electrocardiogram, Routine ECG",
        "X-Ray Knee, 3 Views",
        "Chest X-Ray, 1 View",
    }
)


@dataclass(frozen=True)
class DocumentResult:
    """Resultado de procesar una imagen, también cuando el modelo falla.

    Una respuesta o la validación valen `None` si su llamada no se hizo o falló; en
    ese caso `error` y `error_stage` dicen qué pasó y en qué etapa. Una extracción
    que no cumple el esquema no es un error: queda en `validation`.
    `validation.data` va normalizado con `normalize_extraction()`; la respuesta en
    bruto del modelo sigue en `extraction.content`.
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
        validation=_normalized(
            document_type, validate_extraction(document_type, extraction.content)
        ),
        error=None,
        error_stage=None,
        failed_generation=None,
        attempts=classification.attempts + extraction.attempts,
    )


def normalize_extraction(document_type: str, data: dict) -> dict:
    """Devuelve una copia de `data` con las convenciones del proyecto aplicadas.

    Se corrige aquí y no en el prompt para no depender de que el modelo lo haga:

    - `financials.insurance_adjustment` se guarda en positivo: las facturas lo
      imprimen con signo negativo y la referencia lo guarda en valor absoluto.
    - En los informes de alta, `procedures` queda con un procedimiento por objeto
      (ver `split_procedures()`). En las facturas no se toca: la tabla ya los separa.
    """
    data = dict(data)
    financials = data.get("financials")
    if isinstance(financials, dict):
        adjustment = financials.get("insurance_adjustment")
        if isinstance(adjustment, int | float) and not isinstance(adjustment, bool):
            data["financials"] = {
                **financials,
                "insurance_adjustment": abs(adjustment),
            }
    if document_type == DOCUMENT_TYPE_DISCHARGE_SUMMARY and isinstance(
        data.get("procedures"), list
    ):
        data["procedures"] = split_procedures(data["procedures"])
    return data


def split_procedures(procedures: list) -> list:
    """Separa por comas los procedimientos que el modelo juntó en un solo `desc`.

    Después vuelve a unir dos trozos seguidos si forman un nombre de
    `PROCEDURES_WITH_COMMA`, también cuando el modelo los devolvió en objetos
    distintos. Un elemento que no es `{"desc": texto}` se deja como está. Un
    procedimiento nuevo con coma en el nombre que no esté en la lista acaba partido.
    """
    # Cada trozo es (texto, None) o, si no se puede partir, (None, elemento original).
    pieces: list[tuple[str | None, object]] = []
    for item in procedures:
        desc = item.get("desc") if isinstance(item, dict) else None
        parts = (
            [part.strip() for part in desc.split(",") if part.strip()]
            if isinstance(desc, str)
            else []
        )
        pieces.extend([(part, None) for part in parts] or [(None, item)])

    known = {_procedure_key(name): name for name in PROCEDURES_WITH_COMMA}
    result = []
    position = 0
    while position < len(pieces):
        text, original = pieces[position]
        following = pieces[position + 1][0] if position + 1 < len(pieces) else None
        if text is not None and following is not None:
            joined = known.get(_procedure_key(f"{text}, {following}"))
            if joined is not None:
                result.append({"desc": joined})
                position += 2
                continue
        result.append({"desc": text} if text is not None else original)
        position += 1
    return result


def _procedure_key(name: str) -> str:
    return " ".join(name.split()).casefold()


def _normalized(document_type: str, validation: ValidationResult) -> ValidationResult:
    if validation.data is None:
        return validation
    return replace(
        validation, data=normalize_extraction(document_type, validation.data)
    )
