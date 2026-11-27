"""Pruebas de los mensajes de error para quien usa la app."""

import pytest

from procesamiento_documental.mensajes import (
    IMAGE_ERROR_MESSAGE,
    KIND_CONFIGURATION,
    KIND_EMPTY_FIELD_NAME,
    KIND_EMPTY_QUESTION,
    KIND_FIELD_NOT_FOUND,
    KIND_IMAGE,
    KIND_NO_DOCUMENT,
    STAGE_ADDITIONAL_FIELD,
    STAGE_QUESTION,
    model_error_message,
)
from procesamiento_documental.pipeline import STAGE_CLASSIFICATION, STAGE_EXTRACTION


def test_rejected_extraction_explains_the_failure_and_asks_to_retry():
    message = model_error_message(STAGE_EXTRACTION, "api", 400, "json_validate_failed")

    assert message.problem.startswith("No se ha podido extraer los datos")
    assert "formato" in message.problem
    assert "Procesar documento" in message.action


def test_rejected_classification_names_its_stage():
    message = model_error_message(
        STAGE_CLASSIFICATION, "api", 400, "json_validate_failed"
    )

    assert message.problem.startswith("No se ha podido identificar el tipo")


@pytest.mark.parametrize(
    ("kind", "status_code", "error_code", "expected"),
    [
        ("conexion", None, None, "conexión a internet"),
        ("cuota", 429, None, "límite diario"),
        ("api", 401, "invalid_api_key", "GROQ_API_KEY"),
        ("api", 403, None, "GROQ_MODEL"),
        ("api", 404, "model_not_found", "GROQ_MODEL"),
        ("api", 413, "request_too_large", "Reduce el tamaño"),
        ("api", 400, "invalid_request_error", "legible"),
        ("api", 503, None, "Espera unos minutos"),
    ],
)
def test_each_groq_failure_says_what_to_do(kind, status_code, error_code, expected):
    message = model_error_message(STAGE_EXTRACTION, kind, status_code, error_code)

    assert expected in message.action


def test_unrecognised_classification_asks_for_a_supported_document():
    message = model_error_message(STAGE_CLASSIFICATION, "respuesta")

    assert "factura médica" in message.problem
    assert "Procesar documento" in message.action


def test_unknown_failure_gets_a_generic_message():
    message = model_error_message(None)

    assert message.problem == (
        "No se ha podido procesar el documento por un error inesperado."
    )
    assert "equipo técnico" in message.action


# Fallos de Groq en la consulta y en el campo adicional, con lo que debe decir la
# acción: cada mensaje nombra cómo repetir en esa etapa, no «Procesar documento».
GROQ_FAILURES = [
    ("conexion", None, None, "conexión a internet"),
    ("cuota", 429, None, "límite diario"),
    ("api", 401, "invalid_api_key", "GROQ_API_KEY"),
    ("api", 404, "model_not_found", "GROQ_MODEL"),
    ("api", 503, None, "Espera unos minutos"),
    ("api", 400, "json_validate_failed", "intentarlo de nuevo"),
    ("respuesta", None, None, "intentarlo de nuevo"),
]


@pytest.mark.parametrize(
    ("kind", "status_code", "error_code", "expected"), GROQ_FAILURES
)
def test_question_failures_name_the_chat_and_not_the_process_button(
    kind, status_code, error_code, expected
):
    message = model_error_message(STAGE_QUESTION, kind, status_code, error_code)

    assert message.problem.startswith("No se ha podido responder a la pregunta")
    assert expected in message.action
    assert "Procesar documento" not in message.action


@pytest.mark.parametrize(
    ("kind", "status_code", "error_code", "expected"), GROQ_FAILURES
)
def test_additional_field_failures_name_their_own_button(
    kind, status_code, error_code, expected
):
    message = model_error_message(STAGE_ADDITIONAL_FIELD, kind, status_code, error_code)

    assert message.problem.startswith("No se ha podido extraer el campo adicional")
    assert expected in message.action
    assert "Procesar documento" not in message.action


@pytest.mark.parametrize("stage", [STAGE_QUESTION, STAGE_ADDITIONAL_FIELD])
def test_retry_after_a_failure_names_the_right_control(stage):
    message = model_error_message(stage, "cuota", 429)

    expected = {
        STAGE_QUESTION: "vuelve a enviar la pregunta",
        STAGE_ADDITIONAL_FIELD: "«Extraer campo de la imagen»",
    }[stage]
    assert expected in message.action


def test_rejected_question_does_not_blame_the_image():
    """La consulta no envía la imagen: un 400 o un 413 no hablan de ella."""
    for status_code, error_code in ((400, None), (413, "request_too_large")):
        message = model_error_message(STAGE_QUESTION, "api", status_code, error_code)

        assert "rechazado la petición" in message.problem
        assert "imagen" not in message.action

    message = model_error_message(STAGE_QUESTION, "api", 400, "json_validate_failed")
    assert "imagen" not in message.action


@pytest.mark.parametrize(
    ("stage", "kind", "expected_problem", "expected_action"),
    [
        (STAGE_QUESTION, KIND_EMPTY_QUESTION, "está vacía", "Escribe una pregunta"),
        (
            STAGE_QUESTION,
            KIND_NO_DOCUMENT,
            "no se ha procesado",
            "«Procesar documento»",
        ),
        (
            STAGE_ADDITIONAL_FIELD,
            KIND_NO_DOCUMENT,
            "no se ha procesado",
            "«Procesar documento»",
        ),
        (
            STAGE_ADDITIONAL_FIELD,
            KIND_EMPTY_FIELD_NAME,
            "no se ha escrito su nombre",
            "«Extraer campo de la imagen»",
        ),
        (
            STAGE_ADDITIONAL_FIELD,
            KIND_FIELD_NOT_FOUND,
            "no ha encontrado ese campo",
            "otro nombre",
        ),
        (STAGE_QUESTION, KIND_CONFIGURATION, "falta su configuración", ".env"),
    ],
)
def test_failures_found_before_calling_groq_say_what_to_do(
    stage, kind, expected_problem, expected_action
):
    message = model_error_message(stage, kind)

    assert expected_problem in message.problem
    assert expected_action in message.action


def test_image_failure_has_its_own_message_in_any_stage():
    assert model_error_message(STAGE_ADDITIONAL_FIELD, KIND_IMAGE) == (
        IMAGE_ERROR_MESSAGE
    )


def test_unknown_question_failure_names_the_question():
    message = model_error_message(STAGE_QUESTION)

    assert message.problem == (
        "No se ha podido responder a la pregunta por un error inesperado."
    )
    assert "equipo técnico" in message.action
