"""Pruebas de arranque de la interfaz, sin llamadas a Groq."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from procesamiento_documental.cliente import ModelResponse
from procesamiento_documental.ingesta import load_dataset
from procesamiento_documental.validacion import validate_extraction

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "app.py"


@pytest.fixture
def app(monkeypatch):
    """La app sin el `.env` de la máquina ni las variables de Groq."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    return AppTest.from_file(str(APP_PATH), default_timeout=60)


def _button(app, label):
    return next(button for button in app.button if button.label == label)


def test_chat_requires_a_processed_document(app):
    app.run()

    assert not app.exception
    assert any("Procesa correctamente el documento" in item.value for item in app.info)
    chat_input = app.get("chat_input")
    assert chat_input[0].disabled


def test_missing_api_key_is_reported_and_disables_processing(app):
    app.run()

    assert not app.exception
    assert any("GROQ_API_KEY" in error.value for error in app.error)
    assert _button(app, "Procesar documento").disabled


def test_processed_document_shows_validation_and_tables(app):
    document = load_dataset()[0]
    entities = {**document.ground_truth, "diagnosis": None}
    content = json.dumps(entities)
    app.session_state["document_results"] = {
        str(document.image_path.resolve()): {
            "document_type": document.document_type,
            "processing_seconds": 3.0,
            "entities": entities,
            "validation": validate_extraction(document.document_type, content),
            "classification": ModelResponse("{}", 1.0, 100, 7, 1),
            "extraction": ModelResponse(content, 2.0, 200, 90, 1),
            "error": None,
            "error_stage": None,
            "additional_fields": {},
        }
    }

    app.run()

    assert not app.exception
    assert any("cumple el esquema" in item.value for item in app.success)
    assert any("`diagnosis`" in item.value for item in app.markdown)
    fields = app.dataframe[0].value
    assert "patient.name" in set(fields["campo"])
    assert len(app.dataframe[1].value) == len(entities["procedures"])


def test_failed_extraction_shows_its_stage_without_tables(app):
    document = load_dataset()[0]
    app.session_state["document_results"] = {
        str(document.image_path.resolve()): {
            "document_type": document.document_type,
            "processing_seconds": None,
            "entities": None,
            "validation": None,
            "classification": ModelResponse("{}", 1.0, 100, 7, 1),
            "extraction": None,
            "error": "Error de la API de Groq: json_validate_failed",
            "error_stage": "extraction",
            "additional_fields": {},
        }
    }

    app.run()

    assert not app.exception
    assert any("Error en la extracción" in error.value for error in app.error)
    assert not any("cumple el esquema" in item.value for item in app.success)
