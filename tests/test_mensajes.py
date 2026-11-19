"""Pruebas de los mensajes de error para quien usa la app."""

import pytest

from procesamiento_documental.mensajes import model_error_message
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
