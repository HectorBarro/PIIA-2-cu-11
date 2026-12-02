"""Cliente del modelo: la única pieza que habla con la API de Groq."""

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import groq
import httpx
from jsonschema import Draft202012Validator, FormatChecker

from procesamiento_documental.perfiles import (
    DocumentProfile,
    ProfileError,
    ProfileStore,
    profile_schema,
)
from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
    DOCUMENT_TYPES,
    build_additional_field_request,
    build_batch_question_request,
    build_classification_request,
    build_extraction_request,
    build_format_retry_prompt,
    build_profile_additional_field_request,
    build_profile_detection_request,
    build_profile_extraction_request,
    build_profile_fields_request,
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
# Groq solo garantiza que la salida sea JSON; el esquema se valida en `complete`.
JSON_OBJECT_FORMAT: Final = {"type": "json_object"}
JSON_VALIDATE_FAILED: Final = "json_validate_failed"
# Llamadas por petición, contando las que piden corregir el formato.
MAX_FORMAT_ATTEMPTS: Final = 3
# Límites del mensaje de corrección, para no reenviar salidas degeneradas enteras.
MAX_FEEDBACK_ERRORS: Final = 10
MAX_ECHOED_ANSWER_CHARS: Final = 4000


class ModelError(RuntimeError):
    """La llamada al modelo falló o devolvió una respuesta inutilizable.

    `failed_generation` es el último texto que Groq rechazó en un 400
    `json_validate_failed`, si lo envía. `attempts` son las llamadas hechas hasta el
    fallo, incluidas las que pedían corregir el formato. `status_code` es el código
    HTTP de la respuesta de Groq y `error_code`, el código de error de su cuerpo
    (`json_validate_failed`, `model_not_found`…), si los hay.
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

    Si hubo que pedir al modelo que corrigiera su respuesta, `content` es la última,
    y `latency_s` y los tokens suman todas las llamadas que obtuvieron respuesta.
    `latency_s` no cuenta los errores transitorios ni las esperas. `attempts` cuenta
    todas las llamadas hechas, también las que fallaron.
    """

    content: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    attempts: int


@dataclass(frozen=True)
class _Call:
    """Resultado de una llamada a Groq, ya superados los errores transitorios.

    `rejection` es el 400 `json_validate_failed` si Groq rechazó la salida; entonces
    `content` es el texto rechazado (`failed_generation`) y no hay tokens.
    """

    content: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    attempts: int
    rejection: groq.APIError | None = None


class ModelClient:
    """Llama al modelo de Groq con las peticiones de `prompts.py`."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        max_attempts: int = MAX_ATTEMPTS,
        max_format_attempts: int = MAX_FORMAT_ATTEMPTS,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.model = model
        self._max_attempts = max_attempts
        self._max_format_attempts = max_format_attempts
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

    def complete(self, messages: list[dict], schema: dict) -> ModelResponse:
        """Pide un objeto JSON, lo valida con `schema` y, si falla, pide corregirlo.

        Groq solo garantiza que la salida sea JSON (`json_object`); el esquema se
        comprueba aquí. Si la respuesta no lo cumple, o Groq la rechaza con un 400
        `json_validate_failed` por no ser JSON, se le devuelven al modelo su
        respuesta y los errores, hasta `max_format_attempts` llamadas. Si la última
        sigue sin cumplir el esquema, se devuelve igualmente: quien llama la valida
        y decide. Si la última la rechazó Groq, lanza `ModelError`.
        """
        if self._max_format_attempts < 1:
            raise ValueError("max_format_attempts debe ser al menos 1.")
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        conversation = list(messages)
        calls = latency_s = input_tokens = output_tokens = 0
        for format_attempt in range(1, self._max_format_attempts + 1):
            call = self._call(conversation, calls)
            calls += call.attempts
            latency_s += call.latency_s
            input_tokens += call.input_tokens
            output_tokens += call.output_tokens

            errors = (
                ["The answer is not valid JSON."]
                if call.rejection is not None
                else schema_errors(validator, call.content)
            )
            last = format_attempt == self._max_format_attempts
            if call.rejection is not None and last:
                raise ModelError(
                    f"Error de la API de Groq tras {calls} llamada(s): "
                    f"{call.rejection}",
                    failed_generation=call.content or None,
                    attempts=calls,
                    kind="api",
                    status_code=_status_code(call.rejection),
                    error_code=JSON_VALIDATE_FAILED,
                ) from call.rejection
            if not errors or last:
                return ModelResponse(
                    content=call.content,
                    latency_s=latency_s,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    attempts=calls,
                )
            if call.content:
                conversation.append(
                    {
                        "role": "assistant",
                        "content": call.content[:MAX_ECHOED_ANSWER_CHARS],
                    }
                )
            conversation.append(
                {
                    "role": "user",
                    "content": build_format_retry_prompt(errors[:MAX_FEEDBACK_ERRORS]),
                }
            )
        raise AssertionError("unreachable")

    def _call(self, messages: list[dict], previous_calls: int) -> "_Call":
        """Una llamada a Groq; reintenta con espera los errores transitorios.

        Un 400 `json_validate_failed` no lanza: vuelve como `rejection`, con el texto
        rechazado en `content`, para que `complete()` pida corregirlo.
        """
        for attempt in range(1, self._max_attempts + 1):
            start = time.perf_counter()
            try:
                response = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    response_format=JSON_OBJECT_FORMAT,
                    temperature=TEMPERATURE,
                )
            except RETRYABLE_ERRORS as error:
                wait_s = _retry_wait(error, attempt)
                if attempt == self._max_attempts or wait_s is None:
                    raise ModelError(
                        f"Groq falló tras {attempt} intento(s): {error}",
                        attempts=previous_calls + attempt,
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
                if _error_code(error) == JSON_VALIDATE_FAILED:
                    return _Call(
                        content=_failed_generation(error) or "",
                        latency_s=time.perf_counter() - start,
                        input_tokens=0,
                        output_tokens=0,
                        attempts=attempt,
                        rejection=error,
                    )
                raise ModelError(
                    f"Error de la API de Groq: {error}",
                    failed_generation=_failed_generation(error),
                    attempts=previous_calls + attempt,
                    kind="api",
                    status_code=_status_code(error),
                    error_code=_error_code(error),
                ) from error
            latency_s = time.perf_counter() - start

            if not response.choices or response.choices[0].message.content is None:
                raise ModelError(
                    "Groq no devolvió contenido.", attempts=previous_calls + attempt
                )
            usage = response.usage
            return _Call(
                content=response.choices[0].message.content,
                latency_s=latency_s,
                input_tokens=usage.prompt_tokens if usage else 0,
                output_tokens=usage.completion_tokens if usage else 0,
                attempts=attempt,
            )
        raise ValueError("max_attempts debe ser al menos 1.")

    def classify(self, image_data_url: str) -> tuple[str, ModelResponse]:
        """Clasifica la imagen; devuelve el tipo documental y la respuesta."""
        messages, schema = build_classification_request(image_data_url)
        response = self.complete(messages, schema)
        return parse_classification(response.content), response

    def extract(self, document_type: str, image_data_url: str) -> ModelResponse:
        """Extrae las entidades con el esquema del tipo; devuelve el JSON en bruto."""
        messages, schema = build_extraction_request(
            document_type, image_data_url, load_extraction_schema(document_type)
        )
        return self.complete(messages, schema)

    def propose_profile_fields(
        self, ocr_blocks: list[dict[str, object]]
    ) -> ModelResponse:
        """Propone campos semánticos desde el texto y layout detectados por OCR."""
        messages, schema = build_profile_fields_request(ocr_blocks)
        return self.complete(messages, schema)

    def detect_profile(
        self, profiles: list[DocumentProfile], ocr_blocks: list[dict[str, object]]
    ) -> ModelResponse:
        """Elige entre los perfiles guardados el que encaja con el texto del OCR."""
        messages, schema = build_profile_detection_request(profiles, ocr_blocks)
        return self.complete(messages, schema)

    def extract_with_profile(
        self, profile: DocumentProfile, ocr_blocks: list[dict[str, object]]
    ) -> ModelResponse:
        """Extrae datos y referencias OCR usando el esquema del perfil seleccionado."""
        data_schema = profile_schema(profile)
        messages, response_schema = build_profile_extraction_request(
            profile, ocr_blocks, data_schema
        )
        return self.complete(messages, response_schema)

    def answer_question(
        self,
        context: dict[str, object],
        question: str,
        history: list[dict[str, object]] | None = None,
    ) -> ModelResponse:
        """Responde usando el contexto JSON, sin enviar la imagen al modelo."""
        messages, schema = build_question_request(context, question, history)
        return self.complete(messages, schema)

    def answer_questions(
        self, context: dict[str, object], questions: list[dict[str, str]]
    ) -> ModelResponse:
        """Responde varias preguntas sobre el mismo contexto en una petición."""
        messages, schema = build_batch_question_request(context, questions)
        return self.complete(messages, schema)

    def extract_additional_field(
        self, document_type: str, image_data_url: str, field_name: str
    ) -> ModelResponse:
        """Busca en la imagen un campo adicional solicitado por el usuario."""
        messages, schema = build_additional_field_request(
            document_type, image_data_url, field_name
        )
        return self.complete(messages, schema)

    def extract_additional_field_from_ocr(
        self, profile_name: str, ocr_blocks: list[dict[str, object]], field_name: str
    ) -> ModelResponse:
        """Busca en los bloques OCR de un documento un campo adicional."""
        messages, schema = build_profile_additional_field_request(
            profile_name, ocr_blocks, field_name
        )
        return self.complete(messages, schema)


def load_extraction_schema(document_type: str) -> dict:
    """Genera o lee el esquema del perfil documental solicitado."""
    try:
        return profile_schema(ProfileStore().get(document_type))
    except ProfileError as error:
        raise ValueError(f"Unsupported document type: {document_type!r}") from error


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


def schema_errors(validator: Draft202012Validator, content: str) -> list[str]:
    """Errores de `content` frente al esquema, como `ruta: motivo`; vacía si es válido.

    Son los que se devuelven al modelo para que corrija su respuesta.
    """
    try:
        data = json.loads(content)
    except ValueError:
        return ["The answer is not valid JSON."]
    except RecursionError:
        return ["The answer has too many nesting levels."]
    if not isinstance(data, dict):
        return ["The answer is not a JSON object."]
    try:
        return [
            f"{error.json_path}: {error.message}"
            for error in validator.iter_errors(data)
        ]
    except RecursionError:
        return ["The answer has too many nesting levels."]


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
