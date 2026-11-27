"""Fallos simulados para enseñar en una demostración cómo responde la app.

Con la variable de entorno `DEMO_ERRORES=1`, la app lee el parámetro `fallo` de la
URL (por ejemplo `?fallo=cuota`) y usa `SimulatedClient` en lugar de
`ModelClient`. El cliente simulado no llama a Groq: devuelve una factura de
ejemplo y solo falla en la etapa del escenario elegido. Así se puede procesar el
documento y que falle después el chat. Sin la variable, o sin el parámetro, la
app funciona como siempre.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from procesamiento_documental import localizacion
from procesamiento_documental.cliente import (
    ModelError,
    ModelResponse,
    parse_classification,
)
from procesamiento_documental.localizacion import ErrorOCR
from procesamiento_documental.mensajes import STAGE_ADDITIONAL_FIELD, STAGE_QUESTION
from procesamiento_documental.pipeline import STAGE_CLASSIFICATION, STAGE_EXTRACTION
from procesamiento_documental.prompts import DOCUMENT_TYPE_BILL

DEMO_ENV_VAR: Final = "DEMO_ERRORES"
QUERY_PARAM: Final = "fallo"

# Etapas que no son llamadas a Groq: el arranque de la app y el OCR local.
STAGE_CONFIGURATION: Final = "configuración"
STAGE_OCR: Final = "ocr"

# Factura de ejemplo que devuelve la extracción simulada. Cumple el esquema de
# `Hospital_Bill.json`.
EXAMPLE_BILL: Final = {
    "hospital": {"name": "Hospital de demostración", "address": None, "npi": None},
    "patient": {"name": "Paciente de ejemplo", "dob": "1980-01-01", "mrn": "000123"},
    "diagnosis": "Revisión de rutina",
    "icd_10": None,
    "procedures": [{"desc": "Análisis de sangre", "cpt": "080053", "price": 120.0}],
    "insurance": None,
    "financials": {
        "total_charges": 120.0,
        "insurance_adjustment": None,
        "patient_responsibility": 120.0,
    },
}
# Plan de consulta simulado: el chat responde con el nombre del hospital.
_QUESTION_PLAN: Final = {
    "action": "lookup",
    "fields": [{"source": "entities", "field": "hospital.name"}],
}
_ADDITIONAL_FIELD: Final = {"found": True, "value": "Habitación 204"}
_LATENCY_S: Final = 0.4


@dataclass(frozen=True)
class FailureScenario:
    """Un fallo que se puede provocar en la demostración.

    `name` es el valor de `?fallo=` y `stage`, la etapa que falla. Si hay `error`,
    esa etapa lanza la excepción que crea; si no, devuelve `content` en lugar de
    su respuesta normal.
    """

    name: str
    stage: str
    description: str
    error: Callable[[], Exception] | None = None
    content: str | None = None


def _groq_error(
    message: str,
    kind: str,
    status_code: int | None = None,
    error_code: str | None = None,
    attempts: int = 1,
) -> Callable[[], ModelError]:
    """Fábrica de un `ModelError` como el que da `ModelClient` ante ese fallo."""
    return lambda: ModelError(
        message,
        kind=kind,
        status_code=status_code,
        error_code=error_code,
        attempts=attempts,
    )


_RATE_LIMIT = _groq_error(
    "Error code: 429 - {'error': {'message': 'Rate limit reached for model on "
    "tokens per day (TPD): Limit 200000, Used 199850, Requested 2100.', 'type': "
    "'tokens', 'code': 'rate_limit_exceeded'}}",
    "cuota",
    429,
    "rate_limit_exceeded",
    attempts=5,
)
_CONNECTION = _groq_error("Connection error.", "conexion", attempts=5)
_UNAVAILABLE = _groq_error(
    "Error code: 503 - {'error': {'message': 'Service Unavailable', 'type': "
    "'internal_server_error'}}",
    "api",
    503,
    attempts=5,
)
_MODEL_NOT_FOUND = _groq_error(
    "Error code: 404 - {'error': {'message': 'The model `modelo-inexistente` does "
    "not exist or you do not have access to it.', 'type': 'invalid_request_error', "
    "'code': 'model_not_found'}}",
    "api",
    404,
    "model_not_found",
)


def _unexpected_error() -> Exception:
    return KeyError("hospital")


SCENARIOS: Final = (
    FailureScenario(
        "sin-clave",
        STAGE_CONFIGURATION,
        "La app arranca sin `GROQ_API_KEY`.",
        lambda: RuntimeError("Falta configurar la variable de entorno GROQ_API_KEY."),
    ),
    FailureScenario(
        "clave-invalida",
        STAGE_CLASSIFICATION,
        "Groq no acepta la clave de acceso (401).",
        _groq_error(
            "Error code: 401 - {'error': {'message': 'Invalid API Key', 'type': "
            "'invalid_request_error', 'code': 'invalid_api_key'}}",
            "api",
            401,
            "invalid_api_key",
        ),
    ),
    FailureScenario(
        "modelo-inexistente",
        STAGE_CLASSIFICATION,
        "`GROQ_MODEL` nombra un modelo que no existe (404).",
        _MODEL_NOT_FOUND,
    ),
    FailureScenario(
        "cuota",
        STAGE_CLASSIFICATION,
        "Se ha agotado el límite de uso de Groq (429).",
        _RATE_LIMIT,
    ),
    FailureScenario(
        "sin-conexion",
        STAGE_CLASSIFICATION,
        "No hay conexión a internet.",
        _CONNECTION,
    ),
    FailureScenario(
        "groq-caido",
        STAGE_CLASSIFICATION,
        "Groq tiene un problema temporal (503).",
        _UNAVAILABLE,
    ),
    FailureScenario(
        "imagen-grande",
        STAGE_CLASSIFICATION,
        "La imagen es demasiado grande para Groq (413).",
        _groq_error(
            "Error code: 413 - {'error': {'message': 'Request Entity Too Large', "
            "'type': 'invalid_request_error', 'code': 'request_too_large'}}",
            "api",
            413,
            "request_too_large",
        ),
    ),
    FailureScenario(
        "no-reconocido",
        STAGE_CLASSIFICATION,
        "El modelo no reconoce el documento como factura ni como informe de alta.",
        content=json.dumps({"document_type": "invoice"}),
    ),
    FailureScenario(
        "json-invalido",
        STAGE_EXTRACTION,
        "La extracción sigue sin ser JSON válido tras los 3 intentos (400).",
        _groq_error(
            "Error code: 400 - {'error': {'message': 'Failed to validate JSON. "
            "Please adjust your prompt.', 'type': 'invalid_request_error', 'code': "
            "'json_validate_failed'}}",
            "api",
            400,
            "json_validate_failed",
            attempts=3,
        ),
    ),
    FailureScenario(
        "error-inesperado",
        STAGE_EXTRACTION,
        "Un fallo del propio código al extraer los datos.",
        _unexpected_error,
    ),
    FailureScenario(
        "ocr",
        STAGE_OCR,
        "El OCR local no puede leer la imagen.",
        lambda: ErrorOCR(
            "No se pudo ejecutar el OCR: [ONNXRuntimeError] : 6 : RUNTIME_EXCEPTION"
        ),
    ),
    FailureScenario(
        "consulta-cuota",
        STAGE_QUESTION,
        "Se agota el límite de uso de Groq al preguntar en el chat (429).",
        _RATE_LIMIT,
    ),
    FailureScenario(
        "consulta-sin-conexion",
        STAGE_QUESTION,
        "Se pierde la conexión al preguntar en el chat.",
        _CONNECTION,
    ),
    FailureScenario(
        "consulta-modelo-inexistente",
        STAGE_QUESTION,
        "El modelo deja de estar disponible al preguntar en el chat (404).",
        _MODEL_NOT_FOUND,
    ),
    FailureScenario(
        "consulta-groq-caido",
        STAGE_QUESTION,
        "Groq tiene un problema temporal al preguntar en el chat (503).",
        _UNAVAILABLE,
    ),
    FailureScenario(
        "consulta-respuesta-invalida",
        STAGE_QUESTION,
        "El modelo responde al chat con un texto que no es JSON.",
        content="Lo siento, no puedo ayudarte con eso.",
    ),
    FailureScenario(
        "consulta-error-inesperado",
        STAGE_QUESTION,
        "Un fallo del propio código al responder en el chat.",
        _unexpected_error,
    ),
    FailureScenario(
        "campo-cuota",
        STAGE_ADDITIONAL_FIELD,
        "Se agota el límite de uso de Groq al pedir un campo adicional (429).",
        _RATE_LIMIT,
    ),
    FailureScenario(
        "campo-groq-caido",
        STAGE_ADDITIONAL_FIELD,
        "Groq tiene un problema temporal al pedir un campo adicional (503).",
        _UNAVAILABLE,
    ),
    FailureScenario(
        "campo-no-encontrado",
        STAGE_ADDITIONAL_FIELD,
        "El modelo no encuentra en la imagen el campo pedido.",
        content=json.dumps({"found": False, "value": None}),
    ),
)
SCENARIOS_BY_NAME: Final = {scenario.name: scenario for scenario in SCENARIOS}


@dataclass(frozen=True)
class DemoMode:
    """Lo que pide la URL en modo demostración.

    `scenario` es el escenario pedido, o `None` si su nombre no existe; entonces la
    app funciona como siempre. `note` es la línea que muestra la interfaz.
    """

    scenario: FailureScenario | None
    note: str


def demo_mode(env_value: str | None, requested: str | None) -> DemoMode | None:
    """Modo demostración según `DEMO_ERRORES` y `?fallo=`, o `None` si no aplica."""
    if env_value != "1" or not requested:
        return None
    scenario = SCENARIOS_BY_NAME.get(requested)
    if scenario is None:
        names = ", ".join(f"`{name}`" for name in SCENARIOS_BY_NAME)
        return DemoMode(
            None,
            f"Modo demostración: no existe el fallo simulado «{requested}». La app "
            f"funciona con normalidad. Fallos disponibles: {names}.",
        )
    return DemoMode(
        scenario,
        f"Modo demostración: fallo simulado «{scenario.name}». "
        f"{scenario.description} No se llama a Groq.",
    )


class SimulatedClient:
    """Sustituye a `ModelClient` sin red: solo falla la etapa del escenario."""

    def __init__(self, scenario: FailureScenario) -> None:
        self.scenario = scenario

    def classify(self, image_data_url: str) -> tuple[str, ModelResponse]:
        response = self._respond(
            STAGE_CLASSIFICATION, json.dumps({"document_type": DOCUMENT_TYPE_BILL})
        )
        return parse_classification(response.content), response

    def extract(self, document_type: str, image_data_url: str) -> ModelResponse:
        return self._respond(STAGE_EXTRACTION, json.dumps(EXAMPLE_BILL))

    def answer_question(
        self,
        context: dict[str, object],
        question: str,
        history: list[dict[str, object]] | None = None,
    ) -> ModelResponse:
        return self._respond(STAGE_QUESTION, json.dumps(_QUESTION_PLAN))

    def extract_additional_field(
        self, document_type: str, image_data_url: str, field_name: str
    ) -> ModelResponse:
        return self._respond(STAGE_ADDITIONAL_FIELD, json.dumps(_ADDITIONAL_FIELD))

    def recognize_image(self, image_bytes: bytes) -> list[dict[str, object]]:
        """OCR local de verdad, salvo en el escenario de fallo del OCR."""
        if self.scenario.stage == STAGE_OCR:
            raise self.scenario.error()
        return localizacion.recognize_image(image_bytes)

    def _respond(self, stage: str, content: str) -> ModelResponse:
        if self.scenario.stage == stage:
            if self.scenario.error is not None:
                raise self.scenario.error()
            content = self.scenario.content
        return ModelResponse(content, _LATENCY_S, 0, 0, 1)


def configuration_error(scenario: FailureScenario) -> str | None:
    """Texto del fallo de arranque si el escenario lo simula, o `None`."""
    if scenario.stage == STAGE_CONFIGURATION:
        return str(scenario.error())
    return None
