"""Pruebas del modo demostración de fallos, sin llamar a Groq."""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from procesamiento_documental.cliente import ModelError
from procesamiento_documental.demo_errores import (
    EXAMPLE_BILL,
    SCENARIOS,
    SCENARIOS_BY_NAME,
    STAGE_CONFIGURATION,
    STAGE_OCR,
    SimulatedClient,
    configuration_error,
    demo_mode,
)
from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    extraer_campo_adicional,
    procesar_documento,
    responder_pregunta,
)
from procesamiento_documental.localizacion import ErrorOCR
from procesamiento_documental.mensajes import STAGE_ADDITIONAL_FIELD, STAGE_QUESTION
from procesamiento_documental.pipeline import STAGE_CLASSIFICATION, STAGE_EXTRACTION
from procesamiento_documental.validacion import validate_extraction

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "app.py"
JPEG_BYTES = b"\xff\xd8\xff\xe0fake-jpeg"
NO_FAILURE = SCENARIOS_BY_NAME["consulta-cuota"]
UNEXPECTED = {"error-inesperado", "consulta-error-inesperado"}


def test_demo_mode_needs_the_variable_and_the_parameter():
    assert demo_mode(None, "cuota") is None
    assert demo_mode("0", "cuota") is None
    assert demo_mode("1", None) is None
    assert demo_mode("1", "") is None


def test_demo_mode_describes_the_requested_scenario():
    mode = demo_mode("1", "cuota")

    assert mode.scenario is SCENARIOS_BY_NAME["cuota"]
    assert "«cuota»" in mode.note
    assert "No se llama a Groq" in mode.note


def test_unknown_scenario_lists_the_valid_names():
    mode = demo_mode("1", "no-existe")

    assert mode.scenario is None
    assert "«no-existe»" in mode.note
    assert all(f"`{scenario.name}`" in mode.note for scenario in SCENARIOS)


def test_scenario_names_are_unique_and_each_one_fails_somehow():
    assert len(SCENARIOS_BY_NAME) == len(SCENARIOS)
    for scenario in SCENARIOS:
        assert (scenario.error is None) != (scenario.content is None), scenario.name


def test_example_bill_follows_the_schema():
    validation = validate_extraction("bill", json.dumps(EXAMPLE_BILL))

    assert validation.is_valid, validation.errors


def test_simulated_client_only_fails_in_its_stage():
    client = SimulatedClient(NO_FAILURE)

    result = procesar_documento(client, JPEG_BYTES)

    assert result["error"] is None
    assert result["validation"].is_valid
    with pytest.raises(ErrorProcesamiento) as raised:
        responder_pregunta("¿Qué hospital es?", result, model_client=client)
    assert raised.value.status_code == 429
    assert extraer_campo_adicional(
        JPEG_BYTES, "habitación", result, model_client=client
    ) == {"habitación": "Habitación 204"}


@pytest.mark.parametrize(
    "scenario",
    [s for s in SCENARIOS if s.stage in (STAGE_CLASSIFICATION, STAGE_EXTRACTION)],
    ids=lambda scenario: scenario.name,
)
def test_processing_scenarios_fail_in_their_stage(scenario):
    client = SimulatedClient(scenario)

    if scenario.name in UNEXPECTED:
        with pytest.raises(KeyError):
            procesar_documento(client, JPEG_BYTES)
        return
    result = procesar_documento(client, JPEG_BYTES)

    assert result["error_stage"] == scenario.stage
    assert "error inesperado" not in result["error_message"].problem


def test_question_and_field_scenarios_raise_their_own_errors():
    for scenario in SCENARIOS:
        if scenario.stage not in (STAGE_QUESTION, STAGE_ADDITIONAL_FIELD):
            continue
        client = SimulatedClient(scenario)
        result = procesar_documento(client, JPEG_BYTES)
        expected = KeyError if scenario.name in UNEXPECTED else ErrorProcesamiento
        with pytest.raises(expected):
            if scenario.stage == STAGE_QUESTION:
                responder_pregunta("¿Qué hospital es?", result, model_client=client)
            else:
                extraer_campo_adicional(
                    JPEG_BYTES, "habitación", result, model_client=client
                )


def test_ocr_scenario_fails_only_in_the_ocr(monkeypatch):
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_image", lambda _image: []
    )

    assert SimulatedClient(NO_FAILURE).recognize_image(JPEG_BYTES) == []
    with pytest.raises(ErrorOCR):
        SimulatedClient(SCENARIOS_BY_NAME["ocr"]).recognize_image(JPEG_BYTES)


def test_only_the_startup_scenario_simulates_missing_configuration():
    for scenario in SCENARIOS:
        error = configuration_error(scenario)
        if scenario.stage == STAGE_CONFIGURATION:
            assert "GROQ_API_KEY" in error
        else:
            assert error is None


def test_groq_failures_look_like_the_real_client_errors():
    for scenario in SCENARIOS:
        if scenario.error is None or scenario.stage in (STAGE_CONFIGURATION, STAGE_OCR):
            continue
        error = scenario.error()
        if scenario.name in UNEXPECTED:
            assert not isinstance(error, ModelError)
        else:
            assert isinstance(error, ModelError), scenario.name


# --- La app con cada escenario, como se vería en la demostración ---


@pytest.fixture
def demo_app(monkeypatch):
    """La app en modo demostración, sin `.env`, sin Groq y con un OCR vacío."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.setenv("DEMO_ERRORES", "1")
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_image", lambda _image: []
    )

    def open_app(scenario_name):
        app = AppTest.from_file(str(APP_PATH), default_timeout=60)
        app.query_params["fallo"] = scenario_name
        app.run()
        assert not app.exception
        return app

    return open_app


def _button(app, label):
    return next(button for button in app.button if button.label == label)


def _process(app):
    _button(app, "Procesar documento").click().run()
    assert not app.exception


def _warnings(app):
    return [item.value for item in app.warning]


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda scenario: scenario.name)
def test_each_scenario_shows_its_message_in_the_app(demo_app, scenario):
    app = demo_app(scenario.name)
    assert any(f"«{scenario.name}»" in item.value for item in app.caption)

    if scenario.stage == STAGE_CONFIGURATION:
        assert any("GROQ_API_KEY" in error.value for error in app.error)
        assert _button(app, "Procesar documento").disabled
        return

    _process(app)
    if scenario.stage == STAGE_QUESTION:
        app.get("chat_input")[0].set_value("¿Qué hospital es?").run()
    elif scenario.stage == STAGE_ADDITIONAL_FIELD:
        field = next(
            item
            for item in app.text_input
            if item.label == "Solicitar un campo adicional"
        )
        field.input("número de habitación")
        _button(app, "Extraer campo de la imagen").click().run()

    assert not app.exception
    assert not app.error
    warnings = _warnings(app)
    assert any("Qué hacer" in warning for warning in warnings), warnings
    unexpected = any("error inesperado" in warning for warning in warnings)
    assert unexpected == (scenario.name in UNEXPECTED)
    assert not any("Error code" in warning for warning in warnings)


def test_without_the_variable_the_parameter_is_ignored(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("DEMO_ERRORES", raising=False)
    # Otra prueba puede haber dejado en caché un cliente creado con clave.
    st.cache_resource.clear()
    app = AppTest.from_file(str(APP_PATH), default_timeout=60)
    app.query_params["fallo"] = "consulta-cuota"

    app.run()

    assert not app.exception
    assert not any("Modo demostración" in item.value for item in app.caption)
    # Usa el cliente real: sin clave de Groq no deja procesar.
    assert any("GROQ_API_KEY" in error.value for error in app.error)
    assert _button(app, "Procesar documento").disabled


def test_unknown_scenario_in_the_app_lists_the_valid_names(demo_app):
    app = demo_app("no-existe")

    notes = [item.value for item in app.caption if "Modo demostración" in item.value]
    assert len(notes) == 1
    assert "`cuota`" in notes[0]


def test_the_app_without_a_scenario_has_no_demo_line(demo_app):
    app = demo_app("")

    assert not any("Modo demostración" in item.value for item in app.caption)
