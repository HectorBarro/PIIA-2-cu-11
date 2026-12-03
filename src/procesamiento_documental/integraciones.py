"""Puntos de conexión entre la interfaz y los servicios de procesamiento."""

import json
import re
from collections.abc import Callable
from functools import lru_cache
from typing import Literal, NotRequired, TypedDict

from jsonschema import Draft202012Validator, FormatChecker

from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.ingesta import image_to_data_url
from procesamiento_documental.mensajes import (
    KIND_CONFIGURATION,
    KIND_EMPTY_FIELD_NAME,
    KIND_EMPTY_QUESTION,
    KIND_FIELD_NOT_FOUND,
    KIND_IMAGE,
    KIND_INVALID_RESPONSE,
    KIND_NO_DOCUMENT,
    STAGE_ADDITIONAL_FIELD,
    STAGE_QUESTION,
    UserMessage,
    model_error_message,
)
from procesamiento_documental.perfiles import (
    DocumentProfile,
    ProfileError,
    profile_schema,
    propose_profile_id,
)
from procesamiento_documental.pipeline import process_document
from procesamiento_documental.prompts import DOCUMENT_TYPES
from procesamiento_documental.revision import EntityChange, entity_changes
from procesamiento_documental.validacion import ValidationResult


class ResultadoProcesamiento(TypedDict):
    """Resultado de procesar un documento, también cuando el modelo falla.

    `document_type` es `None` si falló la clasificación. `entities` es el JSON de
    la extracción aunque no cumpla el esquema, o `None` si no hubo validación.
    `processing_seconds` suma las latencias de las dos llamadas, o es `None` si
    alguna falló. `error` es el texto técnico del fallo, en inglés si lo da Groq,
    y `error_message`, la explicación para la persona que usa la app, o `None` si
    no hubo fallo. `additional_fields` guarda los campos pedidos bajo demanda,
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
    error_message: UserMessage | None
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

    status: Literal["answered", "missing", "clarification", "out_of_scope"]
    answer: str
    evidence: list[EvidenciaPregunta]


class IntegracionPendienteError(RuntimeError):
    """Indica que todavía no se ha conectado un servicio de backend."""


class ErrorProcesamiento(RuntimeError):
    """Error de una etapa del procesamiento que la interfaz puede mostrar.

    El texto de la excepción es el detalle técnico. `kind`, `status_code` y
    `error_code` son los del `ModelError` que lo causa, o un motivo `KIND_*` de
    `mensajes.py` si el fallo se detecta sin Groq. `message` es la explicación en
    castellano que muestra la app.
    """

    def __init__(
        self,
        etapa: str,
        detalle: str,
        *,
        kind: str | None = None,
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        self.etapa = etapa
        self.kind = kind
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(f"Error en {etapa}: {detalle}")

    @classmethod
    def from_model_error(cls, etapa: str, error: ModelError) -> "ErrorProcesamiento":
        """Error de `etapa` con el texto y los datos de un fallo del modelo."""
        return cls(
            etapa,
            str(error),
            kind=error.kind,
            status_code=error.status_code,
            error_code=error.error_code,
        )

    @property
    def message(self) -> UserMessage:
        """Qué ha pasado y qué hacer, en castellano."""
        return model_error_message(
            self.etapa, self.kind, self.status_code, self.error_code
        )


def proponer_perfil(
    client: ModelClient, ocr_blocks: list[dict[str, object]]
) -> DocumentProfile:
    """Convierte una propuesta del modelo en un perfil validado y aún no guardado."""
    try:
        response = client.propose_profile_fields(ocr_blocks)
    except ModelError as error:
        raise ErrorProcesamiento("propuesta de perfil", str(error)) from error
    try:
        proposal = json.loads(response.content)
        if (
            not isinstance(proposal, dict)
            or not isinstance(proposal.get("name"), str)
            or not isinstance(proposal.get("fields"), list)
        ):
            raise ValueError("La propuesta no contiene una lista de campos.")
        profile_id = propose_profile_id(proposal.get("name", ""))
        return DocumentProfile.from_dict(
            {
                "id": profile_id,
                "name": proposal.get("name"),
                "description": proposal.get("description", ""),
                "fields": proposal["fields"],
            }
        )
    except (json.JSONDecodeError, ProfileError, ValueError) as error:
        raise ErrorProcesamiento(
            "propuesta de perfil",
            f"El modelo devolvió una propuesta no válida: {error}",
        ) from error


def detectar_perfil(
    client: ModelClient,
    profiles: list[DocumentProfile],
    ocr_blocks: list[dict[str, object]],
) -> DocumentProfile | None:
    """Elige el perfil guardado que encaja con el documento, o `None` si ninguno.

    Una respuesta que no es un id de la lista cuenta como «ninguno»: el modelo no
    puede asignar un perfil que no existe.
    """
    if not profiles:
        return None
    try:
        response = client.detect_profile(profiles, ocr_blocks)
    except ModelError as error:
        raise ErrorProcesamiento("detección de perfil", str(error)) from error
    try:
        profile_id = json.loads(response.content).get("profile_id")
    except (json.JSONDecodeError, AttributeError) as error:
        raise ErrorProcesamiento(
            "detección de perfil", "Groq no devolvió un JSON válido."
        ) from error
    return next((p for p in profiles if p.id == profile_id), None)


def extraer_con_perfil(
    client: ModelClient,
    profile: DocumentProfile,
    ocr_blocks: list[dict[str, object]],
) -> dict[str, object]:
    """Extrae datos con un perfil y valida sus referencias a bloques OCR."""
    try:
        response = client.extract_with_profile(profile, ocr_blocks)
    except ModelError as error:
        raise ErrorProcesamiento("extracción", str(error)) from error
    try:
        result = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            "extracción", "Groq no devolvió un JSON válido."
        ) from error
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("data"), dict)
        or not isinstance(result.get("evidence"), dict)
    ):
        raise ErrorProcesamiento(
            "extracción", "La respuesta no contiene datos y evidencias válidos."
        )

    validator = Draft202012Validator(
        profile_schema(profile), format_checker=FormatChecker()
    )
    errors = sorted(
        validator.iter_errors(result["data"]), key=lambda item: item.json_path
    )
    if errors:
        detail = "; ".join(
            f"{error.json_path}: {error.message}" for error in errors[:5]
        )
        raise ErrorProcesamiento("validación", detail)

    block_ids = {
        block.get("block_id")
        for block in ocr_blocks
        if isinstance(block.get("block_id"), str)
    }
    evidence = result["evidence"]
    for field_path, references in evidence.items():
        if (
            not isinstance(field_path, str)
            or not _evidence_path_exists(result["data"], field_path)
            or not isinstance(references, list)
            or any(not isinstance(reference, str) for reference in references)
            or not set(references).issubset(block_ids)
        ):
            raise ErrorProcesamiento(
                "extracción",
                "Groq devolvió referencias OCR que no pertenecen al documento.",
            )
    return {
        "entities": result["data"],
        "ocr_evidence": evidence,
        "validation": validate_extraction_data(profile, result["data"]),
        "extraction": response,
    }


def _evidence_path_exists(data: dict[str, object], path: str) -> bool:
    value: object = data
    for segment in path.split("."):
        match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_-]*)(?:\[(\d+)\])?", segment)
        if match is None or not isinstance(value, dict):
            return False
        key, index = match.groups()
        if key not in value:
            return False
        value = value[key]
        if index is not None:
            if not isinstance(value, list) or int(index) >= len(value):
                return False
            value = value[int(index)]
    return True


def validate_extraction_data(profile: DocumentProfile, data: dict) -> ValidationResult:
    """Valida datos ya decodificados contra el esquema del perfil."""
    validator = Draft202012Validator(
        profile_schema(profile), format_checker=FormatChecker()
    )
    errors = sorted(validator.iter_errors(data), key=lambda item: item.json_path)
    messages = [f"{error.json_path}: {error.message}" for error in errors]
    return ValidationResult(
        is_valid=not messages,
        data=data,
        errors=messages,
        missing_fields=[],
    )


_MISSING = object()
_MISSING_ANSWER = (
    "No encuentro un valor para el campo solicitado. ¿Puedes confirmar el campo "
    "o concretar qué dato buscas?"
)
_OUT_OF_SCOPE_ANSWER = (
    "Solo puedo responder preguntas relacionadas con el documento cargado."
)
# Límites del resumen del documento: lo que no cabe queda en las evidencias.
_SUMMARY_MAX_FIELDS = 12
_SUMMARY_MAX_EMPTY = 6
_SUMMARY_MAX_LIST = 5
_SUMMARY_MAX_TEXT = 120


@lru_cache(maxsize=1)
def _model_client() -> ModelClient:
    """Reutiliza el cliente de Groq durante la vida del proceso de Streamlit."""
    try:
        return ModelClient.from_env()
    except RuntimeError as error:
        raise ErrorProcesamiento(
            "configuración", str(error), kind=KIND_CONFIGURATION
        ) from error


def procesar_documento(client: ModelClient, imagen: bytes) -> ResultadoProcesamiento:
    """Clasifica la imagen, extrae sus entidades y valida el JSON.

    Un fallo del modelo no lanza excepción: queda en `error` y `error_stage`
    (`classification` o `extraction`). Solo una imagen que no es JPEG ni PNG lanza
    `ErrorProcesamiento`. `error_message` explica el fallo en castellano.
    """
    try:
        image_data_url = image_to_data_url(imagen)
    except ValueError as error:
        raise ErrorProcesamiento("imagen", str(error), kind=KIND_IMAGE) from error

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
        "error_message": (
            model_error_message(
                result.error_stage,
                result.error_kind,
                result.error_status_code,
                result.error_code,
            )
            if result.error
            else None
        ),
        "additional_fields": {},
    }


def responder_pregunta(
    pregunta: str,
    resultado: ResultadoProcesamiento | None,
    historial: list[dict[str, object]] | None = None,
    entidades_validadas: dict[str, object] | None = None,
    *,
    model_client: ModelClient | None = None,
    campos_adicionales_validados: dict[str, str] | None = None,
) -> ResultadoPregunta:
    """Resuelve la pregunta contra el JSON y responde con sus valores.

    Con `entidades_validadas`, el JSON que una persona ha dado por bueno,
    responde con él en lugar del que extrajo el modelo. Con
    `campos_adicionales_validados` responde también con los campos adicionales
    que una persona ha revisado. Cada evidencia lleva los cambios entre lo
    extraído y lo validado que la afectan, y la respuesta los menciona; los de
    los campos adicionales se citan como `additional_fields.<nombre>`. Sin
    `model_client`, crea el cliente desde el entorno.
    """
    if not isinstance(pregunta, str) or not pregunta.strip():
        raise ErrorProcesamiento(
            STAGE_QUESTION, "Escribe una pregunta.", kind=KIND_EMPTY_QUESTION
        )
    context = _question_context(resultado)
    changes: list[EntityChange] = []
    if entidades_validadas is not None:
        changes = entity_changes(context["entities"], entidades_validadas)
        context["entities"] = entidades_validadas
        if campos_adicionales_validados is not None:
            changes += _additional_changes(
                context["additional_fields"], campos_adicionales_validados
            )
            context["additional_fields"] = campos_adicionales_validados
    client = model_client or _model_client()
    try:
        response = client.answer_question(context, pregunta, historial)
    except ModelError as error:
        raise ErrorProcesamiento.from_model_error(STAGE_QUESTION, error) from error

    try:
        response_data = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "Groq no devolvió una respuesta JSON válida.",
            kind=KIND_INVALID_RESPONSE,
        ) from error
    return _validate_question_response(response_data, context, changes)


def responder_preguntas(
    preguntas: list[dict[str, str]],
    resultado: ResultadoProcesamiento | None,
    *,
    model_client: ModelClient | None = None,
) -> list[dict[str, object]]:
    """Responde un lote independiente de preguntas con una llamada al modelo."""
    if not preguntas:
        raise ErrorProcesamiento(STAGE_QUESTION, "El lote debe incluir preguntas.")
    if any(
        not isinstance(question, dict)
        or not isinstance(question.get("id"), str)
        or not question["id"].strip()
        or not isinstance(question.get("question"), str)
        or not question["question"].strip()
        for question in preguntas
    ):
        raise ErrorProcesamiento(
            STAGE_QUESTION, "El lote contiene una pregunta inválida."
        )
    question_ids = [question["id"] for question in preguntas]
    if len(set(question_ids)) != len(question_ids):
        raise ErrorProcesamiento(STAGE_QUESTION, "Los ids del lote deben ser únicos.")

    context = _question_context(resultado)
    client = model_client or _model_client()
    try:
        response = client.answer_questions(context, preguntas)
    except ModelError as error:
        raise ErrorProcesamiento.from_model_error(STAGE_QUESTION, error) from error

    try:
        response_data = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "Groq no devolvió una respuesta JSON válida.",
            kind=KIND_INVALID_RESPONSE,
        ) from error
    if (
        not isinstance(response_data, dict)
        or not isinstance(response_data.get("answers"), list)
        or len(response_data["answers"]) != len(preguntas)
    ):
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "La respuesta por lotes de Groq no tiene el formato esperado.",
            kind=KIND_INVALID_RESPONSE,
        )

    answers_by_id = {}
    for answer in response_data["answers"]:
        if not isinstance(answer, dict) or not isinstance(answer.get("id"), str):
            raise ErrorProcesamiento(
                STAGE_QUESTION,
                "La respuesta por lotes de Groq no tiene el formato esperado.",
                kind=KIND_INVALID_RESPONSE,
            )
        answer_id = answer["id"]
        if answer_id in answers_by_id:
            raise ErrorProcesamiento(
                STAGE_QUESTION,
                "Groq devolvió ids de pregunta duplicados.",
                kind=KIND_INVALID_RESPONSE,
            )
        answers_by_id[answer_id] = answer

    if set(answers_by_id) != set(question_ids):
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "Groq no devolvió una respuesta para cada pregunta del lote.",
            kind=KIND_INVALID_RESPONSE,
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
    *,
    model_client: ModelClient | None = None,
    entidades_validadas: dict | None = None,
    campos_adicionales: dict[str, str] | None = None,
) -> dict[str, str]:
    """Extrae un campo visible en la imagen, separado del esquema original.

    Sin `model_client`, crea el cliente desde el entorno. Con
    `campos_adicionales`, los campos ya guardados en la revisión, y con
    `entidades_validadas`, el último JSON que validó una persona, devuelve el
    valor que ella editó y no el que lee el modelo en la imagen (ver
    `_resolver_campo_adicional`).
    """
    field_name = _requested_field_name(nombre_campo)
    if (
        not isinstance(resultado, dict)
        or resultado.get("document_type") not in DOCUMENT_TYPES
    ):
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            "Procesa correctamente el documento antes de solicitar campos.",
            kind=KIND_NO_DOCUMENT,
        )
    try:
        image_data_url = image_to_data_url(imagen)
    except ValueError as error:
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD, str(error), kind=KIND_IMAGE
        ) from error

    return _resolver_campo_adicional(
        field_name,
        resultado,
        entidades_validadas,
        campos_adicionales,
        model_client,
        lambda client: client.extract_additional_field(
            resultado["document_type"], image_data_url, field_name
        ),
    )


def extraer_campo_adicional_con_perfil(
    bloques_ocr: list[dict[str, object]],
    nombre_campo: str,
    resultado: ResultadoProcesamiento | None,
    *,
    model_client: ModelClient | None = None,
    entidades_validadas: dict | None = None,
    campos_adicionales: dict[str, str] | None = None,
) -> dict[str, str]:
    """Extrae un campo adicional de un documento con perfil genérico.

    Lo busca en los bloques OCR del documento, que pueden ser de un PDF de varias
    páginas, y no en una imagen. Las demás reglas son las de
    `extraer_campo_adicional()`.
    """
    field_name = _requested_field_name(nombre_campo)
    if (
        not isinstance(resultado, dict)
        or not isinstance(resultado.get("profile_id"), str)
        or not isinstance(resultado.get("entities"), dict)
    ):
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            "Procesa correctamente el documento antes de solicitar campos.",
            kind=KIND_NO_DOCUMENT,
        )
    if not bloques_ocr:
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            "No hay texto OCR del documento donde buscar el campo.",
            kind=KIND_NO_DOCUMENT,
        )
    profile_name = resultado.get("profile_name") or resultado["profile_id"]
    return _resolver_campo_adicional(
        field_name,
        resultado,
        entidades_validadas,
        campos_adicionales,
        model_client,
        lambda client: client.extract_additional_field_from_ocr(
            str(profile_name), bloques_ocr, field_name
        ),
    )


def _requested_field_name(nombre_campo: str) -> str:
    field_name = nombre_campo.strip()
    if not field_name:
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            "Escribe el nombre del campo.",
            kind=KIND_EMPTY_FIELD_NAME,
        )
    return field_name


def _resolver_campo_adicional(
    field_name: str,
    resultado: ResultadoProcesamiento,
    entidades_validadas: dict | None,
    campos_adicionales: dict[str, str] | None,
    model_client: ModelClient | None,
    leer_campo: Callable[[ModelClient], ModelResponse],
) -> dict[str, str]:
    """Resuelve un campo adicional, primero con lo que ya editó una persona.

    En este orden: un campo ya guardado en `campos_adicionales`, que se devuelve
    sin leer el documento para no pisar lo editado; un campo del JSON validado
    que una persona corrigió, si el nombre pedido es su ruta o una consulta al
    JSON validado, sin el documento, lo relaciona con él («nombre del paciente»
    con `patient.name`); y, por último, `leer_campo`, que lo busca en el
    documento. Si lo que lee es el valor original que la persona corrigió,
    devuelve el validado.
    """
    stored = next(
        (
            (name, value)
            for name, value in (campos_adicionales or {}).items()
            if name.casefold() == field_name.casefold()
        ),
        None,
    )
    if stored is not None:
        return {stored[0]: stored[1]}

    corrections = _scalar_corrections(resultado, entidades_validadas)
    by_path = next(
        (c for c in corrections if c["field"].casefold() == field_name.casefold()),
        None,
    )
    if by_path is not None:
        return {field_name: _validated_text(by_path, field_name)}

    client = model_client or _model_client()
    corrected_by_name = _correction_named(
        field_name, resultado, entidades_validadas, corrections, client
    )
    if corrected_by_name is not None:
        return {field_name: _validated_text(corrected_by_name, field_name)}

    try:
        response = leer_campo(client)
    except ModelError as error:
        raise ErrorProcesamiento.from_model_error(
            STAGE_ADDITIONAL_FIELD, error
        ) from error

    try:
        response_data = json.loads(response.content)
    except json.JSONDecodeError as error:
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            "Groq no devolvió una respuesta JSON válida.",
            kind=KIND_INVALID_RESPONSE,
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
            STAGE_ADDITIONAL_FIELD,
            "La respuesta de Groq no tiene el formato esperado.",
            kind=KIND_INVALID_RESPONSE,
        )
    value = response_data.get("value")
    if not response_data["found"] or not isinstance(value, str) or not value.strip():
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            f"No se encontró el campo {field_name!r} en el documento.",
            kind=KIND_FIELD_NOT_FOUND,
        )
    corrected = next(
        (c for c in corrections if _same_value(c["original"], value)), None
    )
    if corrected is not None:
        return {field_name: _validated_text(corrected, field_name)}
    return {field_name: value}


def _scalar_corrections(
    resultado: ResultadoProcesamiento, entidades_validadas: dict | None
) -> list[EntityChange]:
    """Campos de valor simple que una persona corrigió respecto al modelo."""
    entities = resultado.get("entities")
    if not isinstance(entities, dict) or not isinstance(entidades_validadas, dict):
        return []
    scalar = (str, int, float)
    return [
        change
        for change in entity_changes(entities, entidades_validadas)
        if isinstance(change["original"], scalar)
        and not isinstance(change["original"], bool)
        and (change["validated"] is None or isinstance(change["validated"], scalar))
    ]


def _correction_named(
    field_name: str,
    resultado: ResultadoProcesamiento,
    entidades_validadas: dict | None,
    corrections: list[EntityChange],
    client: ModelClient,
) -> EntityChange | None:
    """La corrección humana a la que se refiere un nombre en lenguaje natural.

    Pregunta sobre el JSON validado, sin la imagen, a qué ruta se refiere el
    nombre, como hace el chat. Si esa ruta es un campo corregido, devuelve su
    cambio. Si la consulta falla, devuelve `None` y se sigue con la imagen.
    """
    if not corrections:
        return None
    try:
        answer = responder_pregunta(
            f"Valor de «{field_name}»",
            resultado,
            entidades_validadas=entidades_validadas,
            model_client=client,
        )
    except ErrorProcesamiento:
        return None
    if answer["status"] != "answered":
        return None
    paths = {
        item["field"] for item in answer["evidence"] if item["source"] == "entities"
    }
    return next((c for c in corrections if c["field"] in paths), None)


def _validated_text(change: EntityChange, field_name: str) -> str:
    """El valor validado de un campo corregido, o el error si lo vació."""
    validated = change["validated"]
    if validated is None or (isinstance(validated, str) and not validated.strip()):
        raise ErrorProcesamiento(
            STAGE_ADDITIONAL_FIELD,
            f"El campo {field_name!r} se ha dejado sin dato al validar el documento.",
            kind=KIND_FIELD_NOT_FOUND,
        )
    return str(validated)


def _same_value(original: object, extracted: str) -> bool:
    """Si el texto leído en la imagen es el valor original del modelo."""
    first, second = str(original).strip(), extracted.strip()
    if first.casefold() == second.casefold():
        return True
    try:
        return float(first) == float(second)
    except ValueError:
        return False


def _question_context(
    resultado: ResultadoProcesamiento | None,
) -> dict[str, object]:
    if (
        not isinstance(resultado, dict)
        or not isinstance(resultado.get("entities"), dict)
        or not isinstance(resultado.get("document_type"), str)
    ):
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "Procesa correctamente el documento antes de consultarlo.",
            kind=KIND_NO_DOCUMENT,
        )
    context = {
        "document_type": resultado["document_type"],
        "entities": resultado["entities"],
        "additional_fields": resultado.get("additional_fields", {}),
    }
    if isinstance(resultado.get("profile_name"), str):
        context["profile_name"] = resultado["profile_name"]
    return context


def _validate_question_response(
    response_data: object,
    context: dict[str, object],
    changes: list[EntityChange] | None = None,
) -> ResultadoPregunta:
    """Resuelve en `context` las rutas que eligió el modelo y redacta la respuesta.

    `changes` son los cambios entre el JSON del modelo y el de `context`, si
    este es el validado por una persona.
    """
    changes = changes or []
    if not isinstance(response_data, dict):
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "La respuesta de Groq no tiene el formato esperado.",
            kind=KIND_INVALID_RESPONSE,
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
        or action not in {"lookup", "clarify", "summary", "out_of_scope"}
        or not isinstance(raw_fields, list)
    ):
        raise ErrorProcesamiento(
            STAGE_QUESTION,
            "La respuesta de Groq no tiene el formato esperado.",
            kind=KIND_INVALID_RESPONSE,
        )
    if action == "out_of_scope":
        return {
            "status": "out_of_scope",
            "answer": _OUT_OF_SCOPE_ANSWER,
            "evidence": [],
        }
    if action == "summary":
        # El resumen se redacta aquí con los valores del JSON; las rutas que
        # haya podido añadir el modelo se ignoran.
        return _summary_response(context, changes)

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
        if value is _MISSING or _is_empty(value):
            unresolved_fields.append((source, field))
            continue
        evidence_item: EvidenciaPregunta = {
            "source": source,
            "field": field,
            "value": value,
        }
        related_changes = (
            _related_changes(changes, _change_path(source, field))
            if source in {"entities", "additional_fields"}
            else []
        )
        if related_changes:
            evidence_item["changes"] = related_changes
        evidence.append(evidence_item)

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
            # Una persona puede haber vaciado el dato que extrajo el modelo.
            "answer": _missing_field_answer(unresolved_fields)
            + _corrections_text(
                [
                    change
                    for source, field in unresolved_fields
                    if source in {"entities", "additional_fields"}
                    for change in _related_changes(changes, _change_path(source, field))
                ]
            ),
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


def _summary_response(
    context: dict[str, object], changes: list[EntityChange]
) -> ResultadoPregunta:
    """Resumen del documento: su tipo y los campos con valor, leídos del JSON.

    Cada campo con valor es una evidencia, también los que no caben en el texto.
    Las listas se resumen por su número de elementos y los campos vacíos se
    nombran al final.
    """
    fields: list[tuple[str, str, object]] = [
        ("entities", path, value)
        for path, value in _summary_fields(context.get("entities", {}))
    ]
    additional_fields = context.get("additional_fields")
    if isinstance(additional_fields, dict):
        fields += [
            ("additional_fields", name, value)
            for name, value in additional_fields.items()
        ]

    evidence: list[EvidenciaPregunta] = []
    empty_paths: list[str] = []
    related: list[EntityChange] = []
    for source, field, value in fields:
        field_changes = _related_changes(changes, _change_path(source, field))
        related += field_changes
        if _is_empty(value):
            empty_paths.append(_field_path(source, field))
            continue
        item: EvidenciaPregunta = {"source": source, "field": field, "value": value}
        if field_changes:
            item["changes"] = field_changes
        evidence.append(item)

    document = f"`{context['document_type']}`"
    if isinstance(context.get("profile_name"), str):
        document = f"**{context['profile_name']}** ({document})"
    if not evidence:
        paragraphs = [f"Es un documento de tipo {document}, sin datos extraídos."]
    else:
        lines = [
            f"- `{_field_path(item['source'], item['field'])}`: "
            f"{_summary_value(item['value'])}"
            for item in evidence[:_SUMMARY_MAX_FIELDS]
        ]
        hidden = len(evidence) - _SUMMARY_MAX_FIELDS
        if hidden > 0:
            lines.append(f"- … y {hidden} campos más, todos en «Referencias».")
        paragraphs = [
            f"Es un documento de tipo {document}. Sus datos principales son:",
            "\n".join(lines),
        ]
    if empty_paths:
        listed = ", ".join(f"`{path}`" for path in empty_paths[:_SUMMARY_MAX_EMPTY])
        hidden = len(empty_paths) - _SUMMARY_MAX_EMPTY
        more = f" y {hidden} más" if hidden > 0 else ""
        paragraphs.append(f"Sin dato: {listed}{more}.")
    corrections = _corrections_text(related).strip()
    if corrections:
        paragraphs.append(corrections)
    return {
        "status": "answered",
        "answer": "\n\n".join(paragraphs),
        "evidence": evidence,
    }


def _summary_fields(value: object, prefix: str = "") -> list[tuple[str, object]]:
    """Rutas y valores de las entidades, entrando en los objetos pero no en listas."""
    if not isinstance(value, dict):
        return []
    fields: list[tuple[str, object]] = []
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict) and item:
            fields += _summary_fields(item, path)
        else:
            fields.append((path, item))
    return fields


def _summary_value(value: object) -> str:
    """Valor de un campo tal como se muestra en el resumen."""
    if isinstance(value, list):
        if len(value) <= _SUMMARY_MAX_LIST and all(
            isinstance(item, str | int | float | bool) for item in value
        ):
            return ", ".join(_format_value(item) for item in value)
        return "1 elemento" if len(value) == 1 else f"{len(value)} elementos"
    text = _format_value(value)
    if len(text) > _SUMMARY_MAX_TEXT:
        return f"{text[: _SUMMARY_MAX_TEXT - 1]}…"
    return text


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
    corrections = _corrections_text(
        [change for item in evidence for change in item.get("changes", [])]
    )
    if len(evidence) == 1:
        item = evidence[0]
        value = _format_value(item["value"])
        if not conversational:
            return f"{value}.{corrections}" if corrections else value
        path = _field_path(item["source"], item["field"])
        return f"El valor de `{path}` es {value}.{corrections}"
    values = "; ".join(
        f"`{_field_path(item['source'], item['field'])}`: "
        f"{_format_value(item['value'])}"
        for item in evidence
    )
    return f"Los valores consultados son: {values}.{corrections}"


def _corrections_text(changes: list[EntityChange]) -> str:
    """Frases que avisan de los campos corregidos por una persona, o nada."""
    # Varias evidencias pueden compartir un cambio: se menciona una vez.
    unique_changes = {change["field"]: change for change in changes}.values()
    return "".join(
        f" Una persona corrigió `{change['field']}`; "
        + (
            "el modelo no había extraído ningún valor."
            if _is_empty(change["original"])
            else f"el modelo había extraído {_format_value(change['original'])}."
        )
        for change in unique_changes
    )


def _additional_changes(
    extracted: object, validated: dict[str, str]
) -> list[EntityChange]:
    """Cambios de los campos adicionales, con la ruta `additional_fields.<nombre>`."""
    original = extracted if isinstance(extracted, dict) else {}
    return [
        {**change, "field": f"additional_fields.{change['field']}"}
        for change in entity_changes(original, validated)
    ]


def _change_path(source: str, field: str) -> str:
    """La ruta con la que se cita un campo de cada origen en los cambios."""
    if source == "additional_fields":
        return f"additional_fields.{field}"
    return field


def _related_changes(changes: list[EntityChange], field: str) -> list[EntityChange]:
    """Cambios en el campo citado, en uno que lo contiene o en uno contenido en él."""
    return [
        change
        for change in changes
        if _is_inside(field, change["field"]) or _is_inside(change["field"], field)
    ]


def _is_inside(field: str, parent: str) -> bool:
    return field == parent or field.startswith(f"{parent}.")


def _is_empty(value: object) -> bool:
    return (
        value is None
        or (isinstance(value, str) and not value.strip())
        or value == []
        or value == {}
    )


def _format_value(value: object) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _context_value(context: dict[str, object], source: str, field: str) -> object:
    """Resuelve una ruta citada por el modelo dentro del JSON entregado."""
    if source == "metadata":
        if field in {"document_type", "profile_name"}:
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
