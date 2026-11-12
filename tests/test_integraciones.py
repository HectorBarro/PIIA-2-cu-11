"""Pruebas de integración entre la interfaz y el cliente de Groq, sin red."""

import pytest

from procesamiento_documental import integraciones
from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    procesar_documento,
)

JPEG_BYTES = b"\xff\xd8\xff\xe0fake-jpeg"


class FakeModelClient:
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

    def classify(self, image_data_url):
        self.calls.append(("classify", image_data_url))
        if self.classification_error:
            raise self.classification_error
        return "bill", ModelResponse('{"document_type":"bill"}', 0.1, 10, 2, 1)

    def extract(self, document_type, image_data_url):
        self.calls.append(("extract", document_type, image_data_url))
        return ModelResponse(self.extraction_content, 0.2, 20, 4, 1)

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


def test_procesar_documento_clasifica_y_devuelve_entidades(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    result = procesar_documento(JPEG_BYTES)

    assert result["document_type"] == "bill"
    assert result["entities"] == {"patient": {"name": "Ana"}}
    assert result["classification_confidence"] is None
    assert result["processing_seconds"] >= 0
    assert result["additional_fields"] == {}
    assert result["annotated_image"] is None
    assert client.calls == [
        ("classify", "data:image/jpeg;base64,/9j/4GZha2UtanBlZw=="),
        (
            "extract",
            "bill",
            "data:image/jpeg;base64,/9j/4GZha2UtanBlZw==",
        ),
    ]


def test_procesar_documento_indica_error_de_clasificacion(monkeypatch):
    client = FakeModelClient(classification_error=ModelError("API no disponible"))
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento, match="clasificación: API no disponible"):
        procesar_documento(JPEG_BYTES)

    assert [call[0] for call in client.calls] == ["classify"]


@pytest.mark.parametrize("content", ["no es JSON", "[]"])
def test_procesar_documento_rechaza_extraccion_que_no_es_objeto(monkeypatch, content):
    client = FakeModelClient(extraction_content=content)
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento, match="extracción"):
        procesar_documento(JPEG_BYTES)


def test_procesar_documento_indica_configuracion_ausente(monkeypatch):
    def missing_configuration(cls):
        raise RuntimeError("Falta configurar GROQ_API_KEY.")

    monkeypatch.setattr(ModelClient, "from_env", classmethod(missing_configuration))

    with pytest.raises(ErrorProcesamiento, match="GROQ_API_KEY"):
        procesar_documento(JPEG_BYTES)


def test_procesar_documento_indica_formato_de_imagen_no_admitido(monkeypatch):
    monkeypatch.setattr(integraciones, "_model_client", lambda: FakeModelClient())

    with pytest.raises(ErrorProcesamiento, match="imagen:.*JPEG o PNG"):
        procesar_documento(b"not an image")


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
