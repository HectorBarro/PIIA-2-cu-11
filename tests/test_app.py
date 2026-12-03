"""Pruebas de arranque de la interfaz, sin llamadas a Groq."""

import io
import json
from pathlib import Path

import pytest
import streamlit as st
from PIL import Image
from streamlit.testing.v1 import AppTest

from procesamiento_documental.cliente import ModelError, ModelResponse
from procesamiento_documental.ingesta import load_dataset
from procesamiento_documental.integraciones import ErrorProcesamiento
from procesamiento_documental.localizacion import ErrorOCR
from procesamiento_documental.mensajes import (
    OCR_DRAW_ERROR_NOTE,
    OCR_UNAVAILABLE_NOTE,
    STAGE_ADDITIONAL_FIELD,
    STAGE_QUESTION,
    model_error_message,
)
from procesamiento_documental.metricas import BATCH_FIELDS, AggregateReport
from procesamiento_documental.perfiles import (
    DocumentProfile,
    ProfileField,
    ProfileStore,
)
from procesamiento_documental.validacion import validate_extraction

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "app.py"


@pytest.fixture
def app(monkeypatch):
    """La app sin el `.env` de la máquina ni las variables de Groq."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)
    # Sin el RapidOCR real: ni la precarga ni el OCR que corre junto a Groq.
    # Los tests que necesitan líneas OCR lo vuelven a sustituir.
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.warm_up_ocr", lambda: None
    )
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_image",
        lambda _image, **_kwargs: [],
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    return AppTest.from_file(str(APP_PATH), default_timeout=60)


def _button(app, label):
    return next(button for button in app.button if button.label == label)


def test_dataset_image_selector_does_not_require_a_document_type_choice(app):
    app.run()

    assert not app.exception
    assert [selector.label for selector in app.selectbox] == ["Selecciona una imagen"]
    assert len(app.selectbox[0].options) == len(load_dataset())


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


def test_processing_runs_ocr_once_and_saves_its_lines(app, monkeypatch):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    line = {"text": "1039485", "box": (10, 20, 80, 40), "confidence": 0.95}
    calls = []
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
    monkeypatch.setattr(
        "procesamiento_documental.integraciones.procesar_documento",
        lambda _client, _image: _processed(document, document.ground_truth),
    )
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_image",
        lambda _image: calls.append(line) or [line],
    )
    st.cache_resource.clear()

    try:
        app.run()
        _button(app, "Procesar documento").click().run()

        assert not app.exception
        assert app.session_state["document_ocr"][key]["lines"] == [line]
        assert calls == [line]
        result = app.session_state["document_results"][key]
        assert result["total_seconds"] >= 0
        metrics = {metric.label: metric.value for metric in app.metric}
        assert metrics["Latencia del modelo"] != "—"
        assert metrics["Tiempo total"].endswith(" s")
    finally:
        st.cache_resource.clear()


def test_uploaded_pdf_uses_selected_generic_profile_and_ocr_evidence(
    app, monkeypatch, tmp_path
):
    profile_store_init = ProfileStore.__init__
    monkeypatch.setattr(
        ProfileStore,
        "__init__",
        lambda self, directory=None: profile_store_init(self, tmp_path),
    )
    ProfileStore().save(
        DocumentProfile(
            id="account-document",
            name="Documento de cuenta",
            description="",
            fields=(ProfileField(path="account.owner", required=True),),
        )
    )

    class ProfileClient:
        def extract_with_profile(self, _profile, _blocks):
            return ModelResponse(
                '{"data":{"account":{"owner":"Alex"}},'
                '"evidence":{"account.owner":["p1-b1"]}}',
                0.2,
                20,
                4,
                1,
            )

    profile_client = ProfileClient()
    monkeypatch.setattr(
        "procesamiento_documental.cliente.ModelClient.from_env",
        classmethod(lambda _cls: profile_client),
    )
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_pages",
        lambda _pages: [
            {
                "block_id": "p1-b1",
                "page": 1,
                "text": "Account holder Alex",
                "box": (1, 2, 20, 10),
                "confidence": 0.9,
            }
        ],
    )
    output = io.BytesIO()
    Image.new("RGB", (20, 20), color="white").save(output, format="PDF")
    st.cache_resource.clear()

    try:
        app.run()
        app.radio[0].set_value("Subir documentos").run()
        app.file_uploader[0].set_value(
            ("account.pdf", output.getvalue(), "application/pdf")
        ).run()
        next(
            selector
            for selector in app.selectbox
            if selector.label == "Perfil documental"
        ).set_value("account-document").run()
        _button(app, "Procesar documento").click().run()

        assert not app.exception
        result = next(
            result
            for key, result in app.session_state["document_results"].items()
            if key.startswith("upload:")
        )
        assert result["profile_id"] == "account-document"
        assert result["entities"] == {"account": {"owner": "Alex"}}
        assert result["ocr_evidence"] == {"account.owner": ["p1-b1"]}
        assert (
            len(
                app.session_state["document_ocr"][
                    next(
                        key
                        for key in app.session_state["document_ocr"]
                        if key.startswith("upload:")
                    )
                ]["pages"]
            )
            == 1
        )
    finally:
        st.cache_resource.clear()


def _processed(document, entities):
    """Resultado de un documento ya procesado, como lo guarda la app en la sesión."""
    content = json.dumps(entities)
    return {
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


def _fail_if_called(*_args, **_kwargs):
    raise AssertionError("No se debe llamar a Groq.")


def test_valid_result_can_be_marked_as_validated_without_calling_groq(app, monkeypatch):
    monkeypatch.setattr(
        "procesamiento_documental.integraciones.procesar_documento", _fail_if_called
    )
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }

    app.run()

    assert not app.exception
    assert not _button(app, "Marcar como validado").disabled
    assert not app.session_state["document_reviews"][key]["validated"]
    assert any("Pendiente de validación" in item.value for item in app.caption)

    _button(app, "Marcar como validado").click().run()

    assert not app.exception
    assert app.session_state["document_reviews"][key]["validated"]
    assert any("Validado por una persona" in item.value for item in app.success)


def test_invalid_result_cannot_be_marked_as_validated(app):
    document = load_dataset()[0]
    entities = {
        **document.ground_truth,
        "patient": {**document.ground_truth["patient"], "dob": "03/11/1978"},
    }
    app.session_state["document_results"] = {
        str(document.image_path.resolve()): _processed(document, entities)
    }

    app.run()

    assert not app.exception
    assert any("patient.dob" in item.value for item in app.warning)
    assert _button(app, "Marcar como validado").disabled
    assert not any("Validado por una persona" in item.value for item in app.success)


def test_returning_to_a_document_shows_its_edited_tables(app):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    edited = {
        **document.ground_truth,
        "patient": {**document.ground_truth["patient"], "mrn": "MRN-CORREGIDO"},
    }
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    # Lo que queda en la sesión al cambiar de documento: el JSON corregido y la
    # marca, sin el estado de los editores.
    app.session_state["document_reviews"] = {
        key: {"id": 1, "entities": edited, "validated": True}
    }

    app.run()

    assert not app.exception
    assert "MRN-CORREGIDO" in set(app.dataframe[0].value["valor"])
    review = app.session_state["document_reviews"][key]
    assert review["entities"] == edited
    assert review["validated"]
    assert any("Validado por una persona" in item.value for item in app.success)


def _export_buttons(app):
    """Los botones de exportación del documento, por su etiqueta."""
    labels = ("Descargar JSON", "Descargar CSV", "Descargar Excel")
    buttons = {button.label: button for button in app.get("download_button")}
    return [buttons[label] for label in labels]


def test_export_is_only_enabled_once_the_result_is_validated(app):
    document = load_dataset()[0]
    app.session_state["document_results"] = {
        str(document.image_path.resolve()): _processed(document, document.ground_truth)
    }

    app.run()

    assert not app.exception
    assert all(button.disabled for button in _export_buttons(app))
    assert any("para poder exportarlo" in item.value for item in app.caption)

    _button(app, "Marcar como validado").click().run()

    assert not app.exception
    assert not any(button.disabled for button in _export_buttons(app))


def test_invalid_result_cannot_be_exported(app):
    document = load_dataset()[0]
    entities = {
        **document.ground_truth,
        "patient": {**document.ground_truth["patient"], "dob": "03/11/1978"},
    }
    app.session_state["document_results"] = {
        str(document.image_path.resolve()): _processed(document, entities)
    }

    app.run()

    assert not app.exception
    assert all(button.disabled for button in _export_buttons(app))


def test_export_uses_only_the_last_validated_version(app, monkeypatch):
    exported = []

    def to_json_bytes(
        source_file, document_type, entities, validated_by_human, additional_fields
    ):
        exported.append(
            (
                source_file,
                document_type,
                entities,
                validated_by_human,
                additional_fields,
            )
        )
        return b"{}"

    monkeypatch.setattr(
        "procesamiento_documental.exportacion.to_json_bytes", to_json_bytes
    )
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    edited = {
        **document.ground_truth,
        "patient": {**document.ground_truth["patient"], "mrn": "MRN-CORREGIDO"},
    }
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_reviews"] = {
        key: {
            "id": 1,
            "entities": edited,
            "additional_fields": {"nombre del hospital": "Lilavati"},
            "validated": False,
        }
    }

    app.run()

    # Sin ninguna validación no se genera ningún fichero.
    assert not app.exception
    assert exported == []

    _button(app, "Marcar como validado").click().run()

    assert not app.exception
    assert exported[-1] == (
        document.image_path.name,
        document.document_type,
        edited,
        True,
        {"nombre del hospital": "Lilavati"},
    )


def test_export_ignores_edits_made_after_the_last_validation(app, monkeypatch):
    exported = []

    def to_json_bytes(source_file, document_type, entities, validated, additional):
        exported.append((entities, validated, additional))
        return b"{}"

    monkeypatch.setattr(
        "procesamiento_documental.exportacion.to_json_bytes", to_json_bytes
    )
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    later_edit = {
        **document.ground_truth,
        "patient": {**document.ground_truth["patient"], "mrn": "MRN-SIN-VALIDAR"},
    }
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_reviews"] = {
        key: {
            "id": 1,
            "entities": later_edit,
            "additional_fields": {"sala": "9"},
            "validated": False,
            "validated_entities": document.ground_truth,
            "validated_additional_fields": {"sala": "4"},
        }
    }

    app.run()

    assert not app.exception
    assert exported[-1] == (document.ground_truth, True, {"sala": "4"})
    assert any("cambios posteriores sin validar" in item.value for item in app.caption)


@pytest.fixture
def chat_calls(monkeypatch):
    """Sustituye `responder_pregunta()` y guarda lo que recibe en cada llamada."""
    calls = []

    def answer(_question, result, _history, validated_entities, **_kwargs):
        calls.append({"result": result, "validated_entities": validated_entities})
        return {"status": "answered", "answer": "Sí.", "evidence": []}

    monkeypatch.setattr(
        "procesamiento_documental.integraciones.responder_pregunta", answer
    )
    return calls


def _edited(document):
    """El JSON del documento con un procedimiento borrado y otro añadido."""
    added = dict.fromkeys(document.ground_truth["procedures"][0])
    added["desc"] = "Procedimiento añadido"
    return {
        **document.ground_truth,
        "procedures": [*document.ground_truth["procedures"][1:], added],
    }


def _ask(app):
    app.get("chat_input")[0].set_value("¿Qué procedimientos hay?").run()
    assert not app.exception


def test_chat_uses_the_model_json_while_edits_are_not_validated(app, chat_calls):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    edited = _edited(document)
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_reviews"] = {
        key: {"id": 1, "entities": edited, "validated": False}
    }

    app.run()

    assert not app.exception
    assert json.loads(app.json[0].value) == edited
    assert any("JSON extraído por el modelo" in item.value for item in app.caption)

    _ask(app)

    assert chat_calls[0]["validated_entities"] is None
    assert chat_calls[0]["result"]["entities"] == document.ground_truth


def test_chat_uses_the_edited_json_once_it_is_validated(app, chat_calls):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    edited = _edited(document)
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_reviews"] = {
        key: {"id": 1, "entities": edited, "validated": False}
    }

    app.run()
    _button(app, "Marcar como validado").click().run()

    assert not app.exception
    assert any("responde con el JSON validado" in item.value for item in app.caption)

    _ask(app)

    assert chat_calls[0]["validated_entities"] == edited
    assert chat_calls[0]["result"]["entities"] == document.ground_truth


def test_chat_keeps_the_last_validated_json_after_later_edits(app, chat_calls):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    validated = _edited(document)
    edited_later = {**validated, "diagnosis": "Editado después de validar"}
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_reviews"] = {
        key: {
            "id": 1,
            "entities": edited_later,
            "validated": False,
            "validated_entities": validated,
        }
    }

    app.run()

    assert not app.exception
    assert any("cambios posteriores sin validar" in item.value for item in app.caption)

    _ask(app)

    assert chat_calls[0]["validated_entities"] == validated


def test_answer_shows_the_fields_corrected_by_a_person(app):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    change = {"field": "patient.mrn", "original": "1039485", "validated": "MRN-1"}
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El MRN es MRN-1.",
                "evidence": [
                    {
                        "source": "entities",
                        "field": "patient.mrn",
                        "value": "MRN-1",
                        "changes": [change],
                    },
                    {
                        "source": "entities",
                        "field": "patient",
                        "value": {"mrn": "MRN-1"},
                        "changes": [change],
                    },
                ],
            }
        ]
    }

    app.run()

    assert not app.exception
    corrections = [
        item.value for item in app.caption if "Corregido por una persona" in item.value
    ]
    assert len(corrections) == 1
    assert "`patient.mrn`" in corrections[0]
    assert '"1039485"' in corrections[0]


def test_answer_reports_fields_that_the_ocr_could_not_locate(app):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = {key: {"lines": [], "error": None}}
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El MRN es 1039485.",
                "evidence": [
                    {
                        "source": "entities",
                        "field": "patient.mrn",
                        "value": "1039485",
                    }
                ],
            }
        ]
    }

    app.run()

    assert not app.exception
    assert any("patient.mrn" in item.value for item in app.caption)


def test_answer_draws_the_ocr_box_for_its_evidence(app, monkeypatch):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    box = (10, 20, 80, 40)
    draw_calls = []
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = {
        key: {
            "lines": [
                {"text": "1039485", "box": box, "confidence": 0.95},
            ],
            "error": None,
        }
    }
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El MRN es MRN-1.",
                "evidence": [
                    {
                        "source": "entities",
                        "field": "patient.mrn",
                        "value": "MRN-1",
                        "changes": [
                            {
                                "field": "patient.mrn",
                                "original": "1039485",
                                "validated": "MRN-1",
                            }
                        ],
                    }
                ],
            }
        ]
    }
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_evidence_boxes",
        lambda image, boxes: draw_calls.append(boxes) or image,
    )

    app.run()

    assert not app.exception
    assert draw_calls == [[box]]


def test_answer_evidence_is_a_table_inside_a_references_popover(app):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El paciente es Amit Singh.",
                "evidence": [
                    {
                        "source": "entities",
                        "field": "patient.name",
                        "value": "Amit Singh",
                    },
                    {
                        "source": "additional_fields",
                        "field": "procedures",
                        "value": [{"cpt": "99213"}],
                    },
                ],
            }
        ]
    }

    app.run()

    assert not app.exception
    assert any(
        popover.proto.popover.label == "Referencias" for popover in app.get("popover")
    )
    tables = [
        element.value
        for element in app.dataframe
        if list(element.value.columns) == ["Origen", "Campo", "Valor"]
    ]
    assert len(tables) == 1
    assert tables[0].to_dict("records") == [
        {"Origen": "Extraído", "Campo": "patient.name", "Valor": "Amit Singh"},
        {
            "Origen": "Campo adicional",
            "Campo": "procedures",
            "Valor": '[{"cpt": "99213"}]',
        },
    ]
    assert not any('"source"' in code.value for code in app.code)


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
            "error_message": model_error_message(
                "extraction", "api", 400, "json_validate_failed"
            ),
            "additional_fields": {},
        }
    }

    app.run()

    assert not app.exception
    # El único error en rojo es el de la clave de Groq, que el fixture no configura.
    assert all("GROQ_API_KEY" in error.value for error in app.error)
    warnings = [item.value for item in app.warning]
    assert any(
        "No se ha podido extraer los datos" in warning and "Qué hacer" in warning
        for warning in warnings
    )
    assert not any("json_validate_failed" in warning for warning in warnings)
    assert "json_validate_failed" in app.code[0].value
    assert not any("cumple el esquema" in item.value for item in app.success)


def test_unexpected_processing_failure_is_explained_without_a_traceback(
    app, monkeypatch
):
    def fail(*_args):
        raise KeyError("hospital")

    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
    monkeypatch.setattr(
        "procesamiento_documental.integraciones.procesar_documento", fail
    )
    app.run()

    _button(app, "Procesar documento").click().run()

    assert not app.exception
    assert not app.error
    assert any("error inesperado" in item.value for item in app.warning)
    assert "KeyError" in app.code[0].value


def _report_tab(app):
    return app.tabs[2]


def test_report_tab_shows_aggregated_evaluation(app, monkeypatch, tmp_path):
    rows = [
        {
            **dict.fromkeys(BATCH_FIELDS, ""),
            "lote": 1,
            "integrante": 1,
            "fecha": "2026-12-04",
            "modelo": "modelo-de-prueba",
            "prompt_version": "1.3",
            "documento": "bill_1.jpg",
            "tipo_real": "bill",
            "tipo_predicho": "bill",
            "clasificacion_correcta": True,
            "json_valido": True,
            "campos_totales": 2,
            "campos_correctos": 2,
            "campos_ausentes": 0,
            "campos_incorrectos": 0,
            "documento_correcto": True,
            "tiempo_s": 1.5,
            "classification_latency_s": 0.5,
            "extraction_latency_s": 1.0,
            "input_tokens": 100,
            "output_tokens": 10,
            "attempts": 2,
        }
    ]
    report = AggregateReport(path=tmp_path / "evaluacion_agregada.csv", rows=rows)
    monkeypatch.setattr(
        "procesamiento_documental.metricas.load_aggregate", lambda _path: report
    )

    app.run()

    assert not app.exception
    tab = _report_tab(app)
    assert any("Evaluación agregada" in item.value for item in tab.markdown)
    assert any("Resumen por categoría" in item.value for item in tab.markdown)
    assert any(
        metric.label == "Acierto de clasificación" and metric.value == "1/1 (100.0%)"
        for metric in tab.metric
    )
    assert any(
        metric.label == "Latencia p95" and metric.value == "1.50 s"
        for metric in tab.metric
    )
    assert any(
        "evaluacion_agregada.csv" in item.value and "1 lotes" in item.value
        for item in tab.caption
    )
    assert any(
        list(frame.value["documento"]) == ["bill_1.jpg"]
        for frame in tab.dataframe
        if "documento" in frame.value.columns
    )


def test_report_tab_without_evaluation_shows_commands(app, monkeypatch):
    monkeypatch.setattr(
        "procesamiento_documental.metricas.load_aggregate", lambda _path: None
    )

    app.run()

    assert not app.exception
    assert any(
        "python script/agregar_evaluacion.py" in item.value
        for item in _report_tab(app).info
    )


def test_report_tab_survives_an_unreadable_evaluation(app, monkeypatch):
    def broken(_path):
        raise ValueError("evaluacion_agregada.csv no tiene las columnas")

    monkeypatch.setattr("procesamiento_documental.metricas.load_aggregate", broken)

    app.run()

    assert not app.exception
    assert any(
        "evaluacion_agregada.csv" in item.value for item in _report_tab(app).error
    )


def _processed_app(app):
    """La app con el primer documento del dataset ya procesado."""
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    return key


def _assert_friendly_error(app, expected, technical):
    """Hay un aviso con `expected` y el texto técnico solo en el detalle plegado."""
    assert not app.exception
    # El único error en rojo es el de la clave de Groq, que el fixture no configura.
    assert all("GROQ_API_KEY" in error.value for error in app.error)
    warnings = [item.value for item in app.warning]
    assert any(expected in warning and "Qué hacer" in warning for warning in warnings)
    assert not any(technical in warning for warning in warnings)
    assert any(technical in item.value for item in app.code)
    assert not any("Traceback" in item.value for item in app.code)


def test_rate_limit_in_the_chat_is_explained_without_groq_text(app, monkeypatch):
    def fail(*_args, **_kwargs):
        raise ErrorProcesamiento.from_model_error(
            STAGE_QUESTION,
            ModelError(
                "Error code: 429 - Rate limit reached for model",
                kind="cuota",
                status_code=429,
            ),
        )

    monkeypatch.setattr(
        "procesamiento_documental.integraciones.responder_pregunta", fail
    )
    _processed_app(app)
    app.run()

    _ask(app)

    _assert_friendly_error(app, "límite de uso de Groq", "Rate limit reached")
    assert any("vuelve a enviar la pregunta" in item.value for item in app.warning)


def test_unexpected_chat_failure_is_explained_without_a_traceback(app, monkeypatch):
    def fail(*_args, **_kwargs):
        raise KeyError("hospital")

    monkeypatch.setattr(
        "procesamiento_documental.integraciones.responder_pregunta", fail
    )
    _processed_app(app)
    app.run()

    _ask(app)

    _assert_friendly_error(app, "responder a la pregunta", "KeyError")


def test_additional_field_failure_is_explained_without_groq_text(app, monkeypatch):
    def fail(*_args, **_kwargs):
        raise ErrorProcesamiento.from_model_error(
            STAGE_ADDITIONAL_FIELD,
            ModelError("Service Unavailable", kind="api", status_code=503),
        )

    monkeypatch.setattr(
        "procesamiento_documental.integraciones.extraer_campo_adicional", fail
    )
    _processed_app(app)
    app.run()

    field = next(
        item for item in app.text_input if item.label == "Solicitar un campo adicional"
    )
    field.input("número de habitación")
    _button(app, "Extraer campo de la imagen").click().run()

    _assert_friendly_error(app, "problema temporal", "Service Unavailable")
    assert any("Extraer campo de la imagen" in item.value for item in app.warning)


def test_ocr_failure_is_explained_without_the_engine_text(app):
    key = _processed_app(app)
    app.session_state["document_ocr"] = {
        key: {"lines": [], "error": "No se pudo ejecutar el OCR: onnxruntime crashed"}
    }
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El MRN es 1039485.",
                "evidence": [
                    {"source": "entities", "field": "patient.mrn", "value": "1039485"}
                ],
            }
        ]
    }

    app.run()

    _assert_friendly_error(app, "localizar el texto en la imagen", "onnxruntime")
    captions = [item.value for item in app.caption]
    assert OCR_UNAVAILABLE_NOTE in captions
    assert not any("onnxruntime" in caption for caption in captions)


def test_failure_drawing_ocr_boxes_keeps_the_answer(app, monkeypatch):
    def fail(*_args):
        raise ErrorOCR("No se pudo abrir la imagen: cannot identify image file")

    key = _processed_app(app)
    line = {"text": "1039485", "box": (10, 20, 80, 40), "confidence": 0.95}
    app.session_state["document_ocr"] = {key: {"lines": [line], "error": None}}
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El MRN es 1039485.",
                "evidence": [
                    {"source": "entities", "field": "patient.mrn", "value": "1039485"}
                ],
            }
        ]
    }
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_evidence_boxes", fail
    )

    app.run()

    assert not app.exception
    captions = [item.value for item in app.caption]
    assert OCR_DRAW_ERROR_NOTE in captions
    assert not any("cannot identify" in caption for caption in captions)
    assert any("cannot identify" in item.value for item in app.code)


def test_review_shows_additional_fields_as_an_editable_table(app):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    processed = _processed(document, document.ground_truth)
    processed["additional_fields"] = {"nombre del hospital": "Lilavati"}
    app.session_state["document_results"] = {key: processed}

    app.run()

    assert not app.exception
    headers = [markdown.value for markdown in app.markdown]
    assert "##### Campos adicionales" in headers
    tables = [
        element.value
        for element in app.dataframe
        if list(element.value.columns) == ["Campo", "Valor"]
    ]
    # La tabla editable de «Documento» y la de solo lectura del chat.
    assert len(tables) == 2
    for table in tables:
        assert table.to_dict("records") == [
            {"Campo": "nombre del hospital", "Valor": "Lilavati"}
        ]


def test_generic_profile_additional_field_is_extracted_from_ocr_validated_and_exported(
    app, monkeypatch, tmp_path
):
    profile_store_init = ProfileStore.__init__
    monkeypatch.setattr(
        ProfileStore,
        "__init__",
        lambda self, directory=None: profile_store_init(self, tmp_path),
    )
    ProfileStore().save(
        DocumentProfile(
            id="account-document",
            name="Documento de cuenta",
            description="",
            fields=(ProfileField(path="account.owner", required=True),),
        )
    )
    additional_calls = []

    class ProfileClient:
        def extract_with_profile(self, _profile, _blocks):
            return ModelResponse(
                '{"data":{"account":{"owner":"Alex"}},'
                '"evidence":{"account.owner":["p1-b1"]}}',
                0.2,
                20,
                4,
                1,
            )

        def extract_additional_field_from_ocr(self, profile_name, blocks, field_name):
            additional_calls.append((profile_name, blocks, field_name))
            return ModelResponse('{"found":true,"value":"ES12 3456"}', 0.1, 10, 2, 1)

    profile_client = ProfileClient()
    monkeypatch.setattr(
        "procesamiento_documental.cliente.ModelClient.from_env",
        classmethod(lambda _cls: profile_client),
    )
    block = {
        "block_id": "p1-b1",
        "page": 1,
        "text": "Account holder Alex IBAN ES12 3456",
        "box": (1, 2, 20, 10),
        "confidence": 0.9,
    }
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_pages", lambda _pages: [block]
    )
    exported = []

    def to_json_bytes(*args):
        exported.append(args)
        return b"{}"

    monkeypatch.setattr(
        "procesamiento_documental.exportacion.to_json_bytes", to_json_bytes
    )
    output = io.BytesIO()
    Image.new("RGB", (20, 20), color="white").save(output, format="PDF")
    st.cache_resource.clear()

    try:
        app.run()
        app.radio[0].set_value("Subir documentos").run()
        app.file_uploader[0].set_value(
            ("account.pdf", output.getvalue(), "application/pdf")
        ).run()
        next(
            selector
            for selector in app.selectbox
            if selector.label == "Perfil documental"
        ).set_value("account-document").run()
        _button(app, "Procesar documento").click().run()
        assert not app.exception
        key = next(key for key in app.session_state["document_results"])
        # La revisión es una tabla editable, no un cuadro de texto con el JSON.
        assert not any(area.label == "JSON editable" for area in app.text_area)
        assert list(app.session_state["document_reviews"][key]["tables"]) == ["campos"]

        # El campo se busca en el OCR del documento y entra en la revisión.
        next(
            field
            for field in app.text_input
            if field.label == "Solicitar un campo adicional"
        ).set_value("IBAN")
        _button(app, "Extraer campo de la imagen").click().run()

        assert not app.exception
        assert additional_calls == [("Documento de cuenta", [block], "IBAN")]
        review = app.session_state["document_reviews"][key]
        assert review["additional_fields"] == {"IBAN": "ES12 3456"}
        assert not review["validated"]

        # Al validar, la copia validada y la exportación incluyen el campo.
        _button(app, "Marcar como validado").click().run()

        assert not app.exception
        review = app.session_state["document_reviews"][key]
        assert review["validated"]
        assert review["validated_additional_fields"] == {"IBAN": "ES12 3456"}
        assert exported[-1][3:] == (True, {"IBAN": "ES12 3456"})
    finally:
        st.cache_resource.clear()


def test_references_can_be_expanded_into_a_large_dialog(app, monkeypatch):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    box = (10, 20, 80, 40)
    draw_calls = []
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = {
        key: {
            "lines": [{"text": "Amit Singh", "box": box, "confidence": 0.95}],
            "error": None,
        }
    }
    app.session_state["chat_histories"] = {
        key: [
            {
                "role": "assistant",
                "content": "El paciente es Amit Singh.",
                "evidence": [
                    {
                        "source": "entities",
                        "field": "patient.name",
                        "value": "Amit Singh",
                    }
                ],
            }
        ]
    }
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_evidence_boxes",
        lambda image, boxes: draw_calls.append(boxes) or image,
    )

    def reference_tables():
        return [
            element
            for element in app.dataframe
            if list(element.value.columns) == ["Origen", "Campo", "Valor"]
        ]

    app.run()

    assert not app.exception
    assert len(reference_tables()) == 1
    assert len(draw_calls) == 1

    _button(app, "Ampliar").click().run()

    # La tabla y la imagen con sus cajas se repiten en el diálogo.
    assert not app.exception
    assert len(reference_tables()) == 2
    assert len(draw_calls) == 3


def _ocr_state(document, box):
    key = str(document.image_path.resolve())
    return key, {
        key: {
            "pages": [document.image_path.read_bytes()],
            "lines": [
                {
                    "block_id": "p1-b1",
                    "page": 1,
                    "text": "Amit Singh",
                    "box": box,
                    "confidence": 0.9123,
                },
                {
                    "block_id": "p1-b2",
                    "page": 1,
                    "text": "Lilavati Hospital",
                    "box": (5, 6, 70, 30),
                    "confidence": 0.8,
                },
            ],
            "error": None,
        }
    }


def _ocr_tables(app):
    return [
        element.value
        for element in app.dataframe
        if "Izquierda" in list(element.value.columns)
    ]


def test_ocr_view_is_off_until_the_toggle_is_turned_on(app, monkeypatch):
    document = load_dataset()[0]
    key, ocr = _ocr_state(document, (10, 20, 80, 40))
    drawn = []
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_numbered_boxes",
        lambda image, boxes: drawn.append(boxes) or image,
    )
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = ocr

    app.run()

    assert not app.exception
    toggle = next(t for t in app.toggle if t.label == "Ver texto y cajas del OCR")
    assert not toggle.disabled
    assert not toggle.value
    assert _ocr_tables(app) == []
    assert drawn == []


def test_ocr_view_shows_numbered_boxes_and_a_table_of_coordinates(app, monkeypatch):
    document = load_dataset()[0]
    key, ocr = _ocr_state(document, (10, 20, 80, 40))
    drawn = []
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_numbered_boxes",
        lambda image, boxes: drawn.append(boxes) or image,
    )
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = ocr
    app.run()

    next(t for t in app.toggle if t.label == "Ver texto y cajas del OCR").set_value(
        True
    ).run()

    assert not app.exception
    assert drawn == [[(1, (10, 20, 80, 40)), (2, (5, 6, 70, 30))]]
    (table,) = _ocr_tables(app)
    assert table.to_dict("records")[0] == {
        "N.º": 1,
        "Página": 1,
        "Texto": "Amit Singh",
        "Confianza": 0.9123,
        "Izquierda": 10,
        "Arriba": 20,
        "Derecha": 80,
        "Abajo": 40,
        "Bloque": "p1-b1",
    }
    assert any("2 líneas reconocidas" in caption.value for caption in app.caption)


def test_ocr_view_can_be_expanded_into_a_large_dialog(app, monkeypatch):
    document = load_dataset()[0]
    key, ocr = _ocr_state(document, (10, 20, 80, 40))
    drawn = []
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_numbered_boxes",
        lambda image, boxes: drawn.append(boxes) or image,
    )
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = ocr
    app.run()
    next(t for t in app.toggle if t.label == "Ver texto y cajas del OCR").set_value(
        True
    ).run()

    _button(app, "Ampliar").click().run()

    # La imagen con las cajas y la tabla se repiten en el diálogo.
    assert not app.exception
    assert len(_ocr_tables(app)) == 2
    assert len(drawn) == 3


def test_ocr_view_is_disabled_before_the_document_is_processed(app):
    app.run()

    toggles = [t for t in app.toggle if t.label == "Ver texto y cajas del OCR"]
    assert not toggles or toggles[0].disabled


def test_ocr_view_explains_when_the_ocr_failed_or_found_nothing(app):
    document = load_dataset()[0]
    key, ocr = _ocr_state(document, (10, 20, 80, 40))
    app.session_state["document_results"] = {
        key: _processed(document, document.ground_truth)
    }
    app.session_state["document_ocr"] = {key: {**ocr[key], "lines": []}}
    app.run()

    next(t for t in app.toggle if t.label == "Ver texto y cajas del OCR").set_value(
        True
    ).run()

    assert not app.exception
    assert any("no ha encontrado texto" in caption.value for caption in app.caption)

    app.session_state["document_ocr"] = {key: {"lines": [], "error": "fallo"}}
    app.run()

    assert not app.exception
    assert _ocr_tables(app) == []


def _location_tables(app):
    return [
        element.value
        for element in app.dataframe
        if "Ubicación" in list(element.value.columns)
    ]


def _with_additional_fields(app, ocr):
    document = load_dataset()[0]
    key = str(document.image_path.resolve())
    processed = _processed(document, document.ground_truth)
    processed["additional_fields"] = {"paciente": "Amit Singh", "sala": "Z-99"}
    app.session_state["document_results"] = {key: processed}
    if ocr is not None:
        app.session_state["document_ocr"] = {key: ocr}
    return key


def test_additional_fields_show_where_each_value_is_next_to_their_table(
    app, monkeypatch
):
    box = (10, 20, 80, 40)
    drawn = []
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_evidence_boxes",
        lambda image, boxes: drawn.append(boxes) or image,
    )
    _with_additional_fields(
        app,
        {
            "lines": [
                {
                    "block_id": "p1-b1",
                    "page": 1,
                    "text": "Amit Singh",
                    "box": box,
                    "confidence": 0.9,
                }
            ],
            "error": None,
        },
    )

    app.run()

    assert not app.exception
    assert any(
        popover.proto.popover.label == "Ubicación" for popover in app.get("popover")
    )
    (table,) = _location_tables(app)
    assert table.to_dict("records") == [
        {
            "Campo": "paciente",
            "Valor": "Amit Singh",
            "Ubicación": "Localizado",
            "Página": 1,
            "Izquierda": 10,
            "Arriba": 20,
            "Derecha": 80,
            "Abajo": 40,
        },
        {
            "Campo": "sala",
            "Valor": "Z-99",
            "Ubicación": "No localizado",
            "Página": None,
            "Izquierda": None,
            "Arriba": None,
            "Derecha": None,
            "Abajo": None,
        },
    ]
    # La imagen resalta la caja del valor localizado.
    assert drawn == [[box]]
    assert any("No se pudo localizar con fiabilidad" in c.value for c in app.caption)


def test_additional_fields_location_can_be_expanded_into_a_large_dialog(
    app, monkeypatch
):
    drawn = []
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.draw_evidence_boxes",
        lambda image, boxes: drawn.append(boxes) or image,
    )
    _with_additional_fields(
        app,
        {
            "lines": [
                {
                    "block_id": "p1-b1",
                    "page": 1,
                    "text": "Amit Singh",
                    "box": (10, 20, 80, 40),
                    "confidence": 0.9,
                }
            ],
            "error": None,
        },
    )
    app.run()
    assert len(_location_tables(app)) == 1

    _button(app, "Ampliar").click().run()

    # La tabla de coordenadas y la imagen con las cajas se repiten en el diálogo.
    assert not app.exception
    assert len(_location_tables(app)) == 2
    assert len(drawn) == 3


def test_additional_fields_location_without_ocr_says_so(app):
    _with_additional_fields(app, None)

    app.run()

    assert not app.exception
    (table,) = _location_tables(app)
    assert set(table["Ubicación"]) == {"Sin OCR"}
    assert table["Izquierda"].isna().all()


def _two_profiles(monkeypatch, tmp_path):
    profile_store_init = ProfileStore.__init__
    monkeypatch.setattr(
        ProfileStore,
        "__init__",
        lambda self, directory=None: profile_store_init(self, tmp_path),
    )
    ProfileStore().save(
        DocumentProfile(
            id="account-document",
            name="Documento de cuenta",
            description="Datos de una cuenta",
            fields=(ProfileField(path="account.owner", required=True),),
        )
    )


def _upload_pdf(app):
    output = io.BytesIO()
    Image.new("RGB", (20, 20), color="white").save(output, format="PDF")
    app.run()
    app.radio[0].set_value("Subir documentos").run()
    app.file_uploader[0].set_value(
        ("account.pdf", output.getvalue(), "application/pdf")
    ).run()


def _profile_selector(app):
    return next(s for s in app.selectbox if s.label == "Perfil documental")


def _patch_detection(monkeypatch, profile_id):
    class DetectionClient:
        def detect_profile(self, _profiles, _blocks):
            return ModelResponse(json.dumps({"profile_id": profile_id}), 0.1, 5, 1, 1)

        def extract_with_profile(self, _profile, _blocks):
            return ModelResponse(
                '{"data":{"account":{"owner":"Alex"}},'
                '"evidence":{"account.owner":["p1-b1"]}}',
                0.2,
                20,
                4,
                1,
            )

    client = DetectionClient()
    monkeypatch.setattr(
        "procesamiento_documental.cliente.ModelClient.from_env",
        classmethod(lambda _cls: client),
    )
    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_pages",
        lambda _pages: [
            {
                "block_id": "p1-b1",
                "page": 1,
                "text": "Account holder Alex",
                "box": (1, 2, 20, 10),
                "confidence": 0.9,
            }
        ],
    )


def _uploaded_result(app):
    return next(
        r
        for k, r in app.session_state["document_results"].items()
        if k.startswith("upload:")
    )


def test_uploaded_documents_default_to_automatic_profile_detection(
    app, monkeypatch, tmp_path
):
    _two_profiles(monkeypatch, tmp_path)
    _patch_detection(monkeypatch, "account-document")
    st.cache_resource.clear()

    try:
        _upload_pdf(app)

        selector = _profile_selector(app)
        assert selector.value == "__auto__"
        assert selector.options[0] == "Detectar automáticamente"
        assert not _button(app, "Procesar documento").disabled
    finally:
        st.cache_resource.clear()


def test_automatic_detection_extracts_with_the_detected_profile(
    app, monkeypatch, tmp_path
):
    _two_profiles(monkeypatch, tmp_path)
    _patch_detection(monkeypatch, "account-document")
    st.cache_resource.clear()

    try:
        _upload_pdf(app)
        _button(app, "Procesar documento").click().run()

        assert not app.exception
        result = _uploaded_result(app)
        assert result["profile_id"] == "account-document"
        assert result["profile_name"] == "Documento de cuenta"
        assert result["profile_detected"] is True
        assert result["entities"] == {"account": {"owner": "Alex"}}
        # El selector sigue en automatico para el siguiente documento.
        assert _profile_selector(app).value == "__auto__"
        assert any(
            s.value == "Perfil detectado automáticamente: account-document."
            for s in app.success
        )
    finally:
        st.cache_resource.clear()


def test_automatic_detection_without_a_match_moves_to_proposing_a_profile(
    app, monkeypatch, tmp_path
):
    _two_profiles(monkeypatch, tmp_path)
    _patch_detection(monkeypatch, None)
    st.cache_resource.clear()

    try:
        _upload_pdf(app)
        _button(app, "Procesar documento").click().run()

        assert not app.exception
        # No se extrae nada: aun no hay resultado para el documento subido.
        results = app.session_state.get("document_results", {})
        assert not any(k.startswith("upload:") for k in results)
        assert _profile_selector(app).value == "__create_profile__"
        assert any("Ningún perfil guardado encaja" in i.value for i in app.info)
    finally:
        st.cache_resource.clear()


def test_choosing_a_profile_by_hand_skips_the_detection(app, monkeypatch, tmp_path):
    _two_profiles(monkeypatch, tmp_path)
    # Si se llamara a la deteccion, devolveria un perfil que no es el elegido.
    _patch_detection(monkeypatch, "bill")
    st.cache_resource.clear()

    try:
        _upload_pdf(app)
        _profile_selector(app).set_value("account-document").run()
        _button(app, "Procesar documento").click().run()

        assert not app.exception
        result = _uploaded_result(app)
        assert result["profile_id"] == "account-document"
        assert result["profile_detected"] is False
        assert not any("detectado automáticamente" in s.value for s in app.success)
    finally:
        st.cache_resource.clear()
