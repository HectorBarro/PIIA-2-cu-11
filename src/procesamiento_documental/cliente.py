"""Cliente del modelo: la única pieza que habla con la API de Groq."""

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import groq
import httpx

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
    DOCUMENT_TYPES,
    build_additional_field_request,
    build_batch_question_request,
    build_classification_request,
    build_extraction_request,
    build_question_request,
)

# Los esquemas están en `src/`, fuera del paquete (ADR de esquemas): esta ruta
# solo es válida con el paquete instalado en modo editable (`pip install -e .`).
SCHEMA_DIR: Final = Path(__file__).resolve().parents[1]
SCHEMA_PATHS: Final = {
    DOCUMENT_TYPE_BILL: SCHEMA_DIR / "Hospital_Bill.json",
    DOCUMENT_TYPE_DISCHARGE_SUMMARY: SCHEMA_DIR / "Discharge_Summary.json",
}

# Temperatura fija para reducir la variación entre llamadas iguales.
TEMPERATURE: Final = 0
MAX_ATTEMPTS: Final = 5
# Si Groq pide esperar más, el límite agotado no es el de por minuto: no se espera.
MAX_RETRY_WAIT_S: Final = 60.0
# Límite de uso (429), fallos de conexión y de tiempo, y errores 5xx de Groq.
RETRYABLE_ERRORS: Final = (
    groq.RateLimitError,
    groq.APIConnectionError,
    groq.InternalServerError,
)


class ModelError(RuntimeError):
    """La llamada al modelo falló o devolvió una respuesta inutilizable.

    `failed_generation` es el texto que Groq rechazó en un 400 `json_validate_failed`,
    si lo envía. `attempts` son las llamadas hechas hasta el fallo. `status_code` es
    el código HTTP de la respuesta de Groq y `error_code`, el código de error de su
    cuerpo (`json_validate_failed`, `model_not_found`…), si los hay.
    """

    def __init__(
        self,
        message: str,
        *,
        failed_generation: str | None = None,
        attempts: int = 1,
        kind: str = "respuesta",
        status_code: int | None = None,
        error_code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.failed_generation = failed_generation
        self.attempts = attempts
        self.kind = kind
        self.status_code = status_code
        self.error_code = error_code


@dataclass(frozen=True)
class ModelResponse:
    """Texto devuelto por el modelo y datos de la llamada para la evaluación.

    `latency_s` mide solo el intento que tuvo éxito, sin los fallidos ni las esperas.
    """

    content: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    attempts: int


class ModelClient:
    """Llama al modelo de Groq con las peticiones de `prompts.py`."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        max_attempts: int = MAX_ATTEMPTS,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._max_attempts = max_attempts
        # Sin reintentos del SDK: los hace `complete` para medir bien la latencia.
        self._client = groq.Groq(
            api_key=api_key, max_retries=0, http_client=http_client
        )

    @classmethod
    def from_env(cls, **kwargs) -> "ModelClient":
        """Crea el cliente con `GROQ_API_KEY` y `GROQ_MODEL` del entorno.

        No carga `.env`: lo hace el punto de entrada (app o script).
        """
        api_key = os.getenv("GROQ_API_KEY")
        model = os.getenv("GROQ_MODEL")
        if not api_key:
            raise RuntimeError("Falta configurar la variable de entorno GROQ_API_KEY.")
        if not model:
            raise RuntimeError("Falta configurar la variable de entorno GROQ_MODEL.")
        return cls(api_key, model, **kwargs)

    def complete(self, messages: list[dict], response_format: dict) -> ModelResponse:
        """Hace una llamada y reintenta los errores transitorios con espera."""
        for attempt in range(1, self._max_attempts + 1):
            start = time.perf_counter()
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    response_format=response_format,
                    temperature=TEMPERATURE,
                )
            except RETRYABLE_ERRORS as error:
                wait_s = _retry_wait(error, attempt)
                if attempt == self._max_attempts or wait_s is None:
                    raise ModelError(
                        f"Groq falló tras {attempt} intento(s): {error}",
                        attempts=attempt,
                        kind=(
                            "cuota"
                            if isinstance(error, groq.RateLimitError)
                            else "conexion"
                            if isinstance(error, groq.APIConnectionError)
                            else "api"
                        ),
                        status_code=_status_code(error),
                        error_code=_error_code(error),
                    ) from error
                time.sleep(wait_s)
                continue
            except groq.APIError as error:
                raise ModelError(
                    f"Error de la API de Groq: {error}",
                    failed_generation=_failed_generation(error),
                    attempts=attempt,
                    kind="api",
                    status_code=_status_code(error),
                    error_code=_error_code(error),
                ) from error
            latency_s = time.perf_counter() - start

            if not response.choices or response.choices[0].message.content is None:
                raise ModelError("Groq no devolvió contenido.", attempts=attempt)
            usage = response.usage
            return ModelResponse(
                content=response.choices[0].message.content,
                latency_s=latency_s,
                input_tokens=usage.prompt_tokens if usage else 0,
                output_tokens=usage.completion_tokens if usage else 0,
                attempts=attempt,
            )
        raise ValueError("max_attempts debe ser al menos 1.")

    def classify(self, image_data_url: str) -> tuple[str, ModelResponse]:
        """Clasifica la imagen; devuelve el tipo documental y la respuesta."""
        messages, response_format = build_classification_request(image_data_url)
        response = self.complete(messages, response_format)
        return parse_classification(response.content), response

    def extract(self, document_type: str, image_data_url: str) -> ModelResponse:
        """Extrae las entidades con el esquema del tipo; devuelve el JSON en bruto."""
        messages, response_format = build_extraction_request(
            document_type, image_data_url, load_extraction_schema(document_type)
        )
        return self.complete(messages, response_format)

    def answer_question(
        self,
        context: dict[str, object],
        question: str,
        history: list[dict[str, object]] | None = None,
    ) -> ModelResponse:
        """Responde usando el contexto JSON, sin enviar la imagen al modelo."""
        messages, response_format = build_question_request(context, question, history)
        return self.complete(messages, response_format)

    def answer_questions(
        self, context: dict[str, object], questions: list[dict[str, str]]
    ) -> ModelResponse:
        """Responde varias preguntas sobre el mismo contexto en una petición."""
        messages, response_format = build_batch_question_request(context, questions)
        return self.complete(messages, response_format)

    def extract_additional_field(
        self, document_type: str, image_data_url: str, field_name: str
    ) -> ModelResponse:
        """Busca en la imagen un campo adicional solicitado por el usuario."""
        messages, response_format = build_additional_field_request(
            document_type, image_data_url, field_name
        )
        return self.complete(messages, response_format)


def load_extraction_schema(document_type: str) -> dict:
    """Lee el esquema JSON de extracción del tipo documental."""
    if document_type not in SCHEMA_PATHS:
        raise ValueError(f"Unsupported document type: {document_type!r}")
    with SCHEMA_PATHS[document_type].open(encoding="utf-8") as schema_file:
        return json.load(schema_file)


def parse_classification(content: str) -> str:
    """Valida la respuesta de clasificación y devuelve el tipo documental."""
    try:
        result = json.loads(content)
    except json.JSONDecodeError as error:
        raise ModelError("La clasificación no devolvió un JSON válido.") from error
    if (
        not isinstance(result, dict)
        or result.get("document_type") not in DOCUMENT_TYPES
    ):
        raise ModelError(
            "La clasificación debe devolver document_type con uno de estos valores: "
            f"{', '.join(DOCUMENT_TYPES)}."
        )
    return result["document_type"]


def _error_detail(error: groq.APIError, key: str) -> str | None:
    """Valor de texto `key` del objeto `error` del cuerpo de una respuesta de Groq."""
    body = error.body
    details = body.get("error") if isinstance(body, dict) else None
    value = details.get(key) if isinstance(details, dict) else None
    return value if isinstance(value, str) else None


def _failed_generation(error: groq.APIError) -> str | None:
    """Texto rechazado que Groq adjunta al cuerpo de un 400 `json_validate_failed`."""
    return _error_detail(error, "failed_generation")


def _error_code(error: groq.APIError) -> str | None:
    """Código de error de Groq (`json_validate_failed`, `model_not_found`…)."""
    return _error_detail(error, "code")


def _status_code(error: groq.APIError) -> int | None:
    """Código HTTP de la respuesta de Groq, o `None` si no llegó a haberla."""
    return error.status_code if isinstance(error, groq.APIStatusError) else None


def _retry_wait(error: groq.APIError, attempt: int) -> float | None:
    """Segundos de espera antes del siguiente intento, o `None` si no merece la pena.

    Respeta la cabecera `retry-after` de Groq; si no viene, espera 2, 4, 8… segundos.
    """
    if isinstance(error, groq.APIStatusError):
        retry_after = error.response.headers.get("retry-after")
        try:
            wait_s = float(retry_after) if retry_after is not None else None
        except ValueError:
            wait_s = None
        if wait_s is not None:
            return wait_s if wait_s <= MAX_RETRY_WAIT_S else None
    return min(2.0**attempt, MAX_RETRY_WAIT_S)
