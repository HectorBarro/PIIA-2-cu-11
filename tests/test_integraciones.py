"""Pruebas de integración entre la interfaz y el cliente de Groq, sin red."""

import json

import httpx
import pytest
from conftest import _client, _completion

from procesamiento_documental import integraciones
from procesamiento_documental.cliente import ModelClient, ModelResponse
from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    procesar_documento,
)

JPEG_BYTES = b"\xff\xd8\xff\xe0fake-jpeg"
JPEG_DATA_URL = "data:image/jpeg;base64,/9j/4GZha2UtanBlZw=="
BILL_CLASSIFICATION = '{"document_type": "bill"}'
BILL = {
    "hospital": {"name": "Lilavati Hospital", "address": None, "npi": None},
    "patient": {"name": "Amit Singh", "dob": "1978-11-03", "mrn": None},
    "diagnosis": None,
    "icd_10": None,
    "procedures": [{"desc": "IV Therapy", "cpt": "0260", "price": 243}],
    "insurance": None,
    "financials": {
        "total_charges": 243,
        "insurance_adjustment": None,
        "patient_responsibility": None,
    },
}


class FakeModelClient:
<<<<<<< HEAD
    def __init__(
        self,
        *,
        classification_error=None,
        extraction_content=None,
        question_content=None,
        batch_question_content=None,
        additional_field_content=None,
    ):
        self.classification_error = classification_error
        self.extraction_content = extraction_content or '{"patient": {"name": "Ana"}}'
=======
    def __init__(self, *, question_content=None, additional_field_content=None):
>>>>>>> d06cca564e17d3a71e978283e030c7d1a14f12b4
        self.question_content = question_content or (
            '{"status":"answered","answer":"Hospital Central",'
            '"evidence":[{"source":"entities","field":"hospital"}]}'
        )
        self.batch_question_content = batch_question_content or (
            '{"answers":[{"id":"hospital","status":"answered",'
            '"answer":"Hospital Central","evidence":['
            '{"source":"entities","field":"hospital.name"}]}]}'
        )
        self.additional_field_content = additional_field_content or (
            '{"found":true,"value":"Habitación 12"}'
        )
        self.calls = []

    def answer_question(self, context, question, history):
        self.calls.append(("answer_question", context, question, history))
        return ModelResponse(self.question_content, 0.1, 10, 2, 1)

    def answer_questions(self, context, questions):
        self.calls.append(("answer_questions", context, questions))
        return ModelResponse(self.batch_question_content, 0.1, 10, 2, 1)

    def extract_additional_field(self, document_type, image_data_url, field_name):
        self.calls.append(
            ("extract_additional_field", document_type, image_data_url, field_name)
        )
        return ModelResponse(self.additional_field_content, 0.1, 10, 2, 1)


def test_procesar_documento_devuelve_tipo_entidades_y_validacion():
    requests = []
    client = _client(
        [_completion(BILL_CLASSIFICATION), _completion(json.dumps(BILL))], requests
    )

    result = procesar_documento(client, JPEG_BYTES)

    assert result["document_type"] == "bill"
    assert result["entities"] == BILL
    assert result["validation"].is_valid
    assert result["processing_seconds"] == (
        result["classification"].latency_s + result["extraction"].latency_s
    )
    assert (result["error"], result["error_stage"]) == (None, None)
    assert result["additional_fields"] == {}
    sent_images = [
        request["messages"][1]["content"][1]["image_url"]["url"] for request in requests
    ]
    assert sent_images == [JPEG_DATA_URL, JPEG_DATA_URL]


def test_procesar_documento_conserva_entidades_que_no_cumplen_el_esquema():
    client = _client(
        [_completion(BILL_CLASSIFICATION), _completion('{"hospital": null}')], []
    )

    result = procesar_documento(client, JPEG_BYTES)

    assert result["entities"] == {"hospital": None}
    assert not result["validation"].is_valid
    assert result["error"] is None


def test_procesar_documento_indica_error_de_clasificacion():
    requests = []
    client = _client([_completion('{"document_type": "invoice"}')], requests)

    result = procesar_documento(client, JPEG_BYTES)

    assert result["document_type"] is None
    assert result["entities"] is None
    assert result["processing_seconds"] is None
    assert result["error_stage"] == "classification"
    assert len(requests) == 1


def test_procesar_documento_indica_extraccion_rechazada_por_groq():
    rejection = httpx.Response(
        400,
        json={
            "error": {
                "message": "Generated JSON does not match the expected schema.",
                "code": "json_validate_failed",
                "failed_generation": "{",
            }
        },
    )
    client = _client([_completion(BILL_CLASSIFICATION), rejection], [])

    result = procesar_documento(client, JPEG_BYTES)

    assert result["document_type"] == "bill"
    assert result["entities"] is None
    assert result["processing_seconds"] is None
    assert result["error_stage"] == "extraction"
    assert "json_validate_failed" in result["error"]


def test_procesar_documento_indica_formato_de_imagen_no_admitido():
    client = _client([], [])

    with pytest.raises(ErrorProcesamiento, match="imagen:.*JPEG o PNG"):
        procesar_documento(client, b"not an image")


def test_consulta_indica_configuracion_ausente(monkeypatch):
    def missing_configuration(cls):
        raise RuntimeError("Falta configurar GROQ_API_KEY.")

    monkeypatch.setattr(ModelClient, "from_env", classmethod(missing_configuration))
    integraciones._model_client.cache_clear()
    result = {"document_type": "bill", "entities": {}, "additional_fields": {}}

    with pytest.raises(ErrorProcesamiento, match="GROQ_API_KEY"):
        integraciones.responder_pregunta("¿Qué hospital?", result)


def test_responder_pregunta_verifica_y_devuelve_citas_del_json(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta("¿De qué hospital es?", result)

    assert answer == {
        "status": "answered",
        "answer": "Hospital Central",
        "evidence": [
            {
                "source": "entities",
                "field": "hospital",
                "value": "Hospital Central",
            }
        ],
    }
    assert client.calls[0][0] == "answer_question"
    assert "Hospital Central" in str(client.calls[0][1])


def test_responder_preguntas_consulta_un_lote_y_devuelve_resultados_en_orden():
    client = FakeModelClient(
        batch_question_content=(
            '{"answers":['
            '{"id":"weather","status":"out_of_scope","answer":"Soleado",'
            '"evidence":[]},'
            '{"id":"hospital","status":"answered","answer":"Hospital Central",'
            '"evidence":[{"source":"entities","field":"hospital.name"}]}]}'
        )
    )
    questions = [
        {"id": "hospital", "question": "¿De qué hospital es?"},
        {"id": "weather", "question": "¿Qué tiempo hace?"},
    ]
    result = {
        "document_type": "bill",
        "entities": {"hospital": {"name": "Hospital Central"}},
        "additional_fields": {},
    }

    answers = integraciones.responder_preguntas(questions, result, model_client=client)

    assert [answer["id"] for answer in answers] == ["hospital", "weather"]
    assert answers[0] == {
        "id": "hospital",
        "status": "answered",
        "answer": "Hospital Central",
        "evidence": [
            {
                "source": "entities",
                "field": "hospital.name",
                "value": "Hospital Central",
            }
        ],
    }
    assert answers[1]["status"] == "out_of_scope"
    assert [call[0] for call in client.calls] == ["answer_questions"]


def test_responder_preguntas_rechaza_ids_que_no_corresponden_al_lote():
    client = FakeModelClient(
        batch_question_content=(
            '{"answers":[{"id":"unexpected","status":"missing",'
            '"answer":"","evidence":[]}]}'
        )
    )
    result = {
        "document_type": "bill",
        "entities": {"hospital": {"name": "Hospital Central"}},
        "additional_fields": {},
    }

    with pytest.raises(ErrorProcesamiento, match="cada pregunta del lote"):
        integraciones.responder_preguntas(
            [{"id": "hospital", "question": "¿Qué hospital?"}],
            result,
            model_client=client,
        )


def test_responder_pregunta_puede_citar_el_tipo_del_documento(monkeypatch):
    client = FakeModelClient(
        question_content=(
            '{"status":"answered","answer":"Es una factura médica.",'
            '"evidence":[{"source":"metadata","field":"document_type"}]}'
        )
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": {"name": "Hospital Central"}},
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta(
        "¿Es una factura o un alta médica?", result
    )

    assert answer["status"] == "answered"
    assert answer["evidence"] == [
        {"source": "metadata", "field": "document_type", "value": "bill"}
    ]


def test_responder_pregunta_puede_citar_cargos_totales_anidados(monkeypatch):
    client = FakeModelClient(
        question_content=(
            '{"status":"answered","answer":"1280.5",'
            '"evidence":[{"source":"entities",'
            '"field":"financials.total_charges"}]}'
        )
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"financials": {"total_charges": 1280.5}},
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta("¿Cuál ha sido el coste total?", result)

    assert answer["status"] == "answered"
    assert answer["evidence"] == [
        {
            "source": "entities",
            "field": "financials.total_charges",
            "value": 1280.5,
        }
    ]


def test_responder_pregunta_admite_citas_de_campos_adicionales(monkeypatch):
    client = FakeModelClient(
        question_content=(
            '{"status":"answered","answer":"Habitación 12",'
            '"evidence":[{"source":"additional_fields","field":"room number"}]}'
        )
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {"room number": "Habitación 12"},
    }

    answer = integraciones.responder_pregunta("¿Qué habitación?", result)

    assert answer["status"] == "answered"
    assert answer["evidence"][0]["source"] == "additional_fields"
    assert answer["evidence"][0]["value"] == "Habitación 12"


def test_responder_pregunta_no_acepta_citas_que_no_existen(monkeypatch):
    client = FakeModelClient(
        question_content=(
            '{"status":"answered","answer":"La fecha es mañana",'
            '"evidence":[{"source":"entities","field":"admission_date"}]}'
        )
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "discharge_summary",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta("¿Qué fecha?", result)

    assert answer["status"] == "missing"
    assert "no aparece" in answer["answer"]
    assert answer["evidence"] == []


def test_responder_pregunta_rechaza_preguntas_fuera_de_alcance(monkeypatch):
    client = FakeModelClient(
        question_content='{"status":"out_of_scope","answer":"El clima es soleado",'
        '"evidence":[]}'
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta("¿Qué tiempo hace?", result)

    assert answer["status"] == "out_of_scope"
    assert "solo puedo responder" in answer["answer"].casefold()


def test_responder_pregunta_exige_documento_procesado():
    with pytest.raises(ErrorProcesamiento, match="Procesa correctamente"):
        integraciones.responder_pregunta("¿Qué hospital?", None)


def test_extraer_campo_adicional_separa_el_valor_del_esquema(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {},
    }

    extracted = integraciones.extraer_campo_adicional(
        JPEG_BYTES, "  número de habitación  ", result
    )

    assert extracted == {"número de habitación": "Habitación 12"}
    assert client.calls[0][0] == "extract_additional_field"
    assert client.calls[0][1] == "bill"
    assert client.calls[0][3] == "número de habitación"


def test_extraer_campo_adicional_informa_si_no_se_encuentra(monkeypatch):
    client = FakeModelClient(additional_field_content='{"found":false,"value":null}')
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {},
    }

    with pytest.raises(ErrorProcesamiento, match="No se encontró el campo"):
        integraciones.extraer_campo_adicional(JPEG_BYTES, "room number", result)
