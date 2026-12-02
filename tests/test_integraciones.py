"""Pruebas de integración entre la interfaz y el cliente de Groq, sin red."""

import json

import httpx
import pytest
from conftest import _client, _completion

from procesamiento_documental import integraciones
from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    detectar_perfil,
    extraer_con_perfil,
    procesar_documento,
    proponer_perfil,
)
from procesamiento_documental.mensajes import (
    KIND_CONFIGURATION,
    KIND_EMPTY_FIELD_NAME,
    KIND_EMPTY_QUESTION,
    KIND_FIELD_NOT_FOUND,
    KIND_IMAGE,
    KIND_INVALID_RESPONSE,
    KIND_NO_DOCUMENT,
    STAGE_ADDITIONAL_FIELD,
    STAGE_QUESTION,
)
from procesamiento_documental.perfiles import DocumentProfile, ProfileField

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
    def __init__(
        self,
        *,
        question_content=None,
        batch_question_content=None,
        additional_field_content=None,
    ):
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


class FakeProfileModelClient:
    def __init__(self, *, proposal=None, extraction=None):
        self.proposal = proposal or json.dumps(
            {
                "name": "Extracto bancario",
                "description": "Datos principales",
                "fields": [
                    {
                        "path": "account.owner",
                        "type": "string",
                        "required": True,
                        "description": "Titular de la cuenta",
                    }
                ],
            }
        )
        self.extraction = extraction or json.dumps(
            {
                "data": {"account": {"owner": "Alex"}},
                "evidence": {"account.owner": ["p1-b1"]},
            }
        )

    def propose_profile_fields(self, _blocks):
        return ModelResponse(self.proposal, 0.1, 10, 2, 1)

    def extract_with_profile(self, _profile, _blocks):
        return ModelResponse(self.extraction, 0.2, 20, 4, 1)


def test_proponer_perfil_valida_y_normaliza_la_propuesta():
    profile = proponer_perfil(FakeProfileModelClient(), [])

    assert profile.id == "extracto-bancario"
    assert profile.fields == (
        ProfileField(
            path="account.owner",
            type="string",
            required=True,
            description="Titular de la cuenta",
        ),
    )


def test_proponer_perfil_rechaza_rutas_invalidas():
    client = FakeProfileModelClient(
        proposal=json.dumps(
            {
                "name": "Perfil",
                "description": "",
                "fields": [{"path": "name];", "type": "string", "required": False}],
            }
        )
    )

    with pytest.raises(ErrorProcesamiento, match="propuesta de perfil"):
        proponer_perfil(client, [])


def test_extraer_con_perfil_valida_datos_y_evidencias_ocr():
    profile = DocumentProfile(
        id="person-document",
        name="Documento de persona",
        description="",
        fields=(ProfileField(path="account.owner", required=True),),
    )
    blocks = [{"block_id": "p1-b1", "text": "Alex", "page": 1}]

    result = extraer_con_perfil(FakeProfileModelClient(), profile, blocks)

    assert result["entities"] == {"account": {"owner": "Alex"}}
    assert result["ocr_evidence"] == {"account.owner": ["p1-b1"]}
    assert result["validation"].is_valid


def test_extraer_con_perfil_rechaza_referencias_ocr_desconocidas():
    profile = DocumentProfile(
        id="person-document",
        name="Documento de persona",
        description="",
        fields=(ProfileField(path="account.owner", required=True),),
    )
    client = FakeProfileModelClient(
        extraction=json.dumps(
            {
                "data": {"account": {"owner": "Alex"}},
                "evidence": {"account.owner": ["p9-b9"]},
            }
        )
    )

    with pytest.raises(ErrorProcesamiento, match="referencias OCR"):
        extraer_con_perfil(client, profile, [{"block_id": "p1-b1"}])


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
    assert result["error_message"] is None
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
    assert "factura médica" in result["error_message"].problem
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
    assert result["error_message"].problem.startswith(
        "No se ha podido extraer los datos"
    )
    assert "Procesar documento" in result["error_message"].action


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


def test_responder_pregunta_admite_un_perfil_documental_personalizado(monkeypatch):
    client = FakeModelClient(
        question_content=(
            '{"action":"lookup","fields":['
            '{"source":"entities","field":"account.owner"}]}'
        )
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "extracto-bancario",
        "entities": {"account": {"owner": "Alex"}},
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta("¿Quién es el titular?", result)

    assert answer["status"] == "answered"
    assert answer["evidence"][0]["field"] == "account.owner"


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


def _corrected_bill():
    result = {
        "document_type": "bill",
        "entities": {"patient": {"name": "Amit Singh"}, "hospital": "Lilavati"},
        "additional_fields": {},
    }
    validated = {"patient": {"name": "Amit Singh Jr."}, "hospital": "Lilavati"}
    return result, validated


def test_campo_adicional_corregido_devuelve_el_valor_validado(monkeypatch):
    # El modelo lee en la imagen el valor original, pero una persona lo corrigió.
    client = FakeModelClient(
        additional_field_content='{"found":true,"value":"amit singh"}'
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result, validated = _corrected_bill()

    extracted = integraciones.extraer_campo_adicional(
        JPEG_BYTES, "nombre del paciente", result, entidades_validadas=validated
    )

    assert extracted == {"nombre del paciente": "Amit Singh Jr."}


def test_campo_adicional_por_nombre_natural_usa_el_json_validado(monkeypatch):
    # La imagen daría otro texto, pero la consulta al JSON validado ya lo resuelve.
    client = FakeModelClient(
        question_content=(
            '{"status":"answered","answer":"x",'
            '"evidence":[{"source":"entities","field":"patient.name"}]}'
        ),
        additional_field_content='{"found":true,"value":"A. Singh"}',
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result, validated = _corrected_bill()

    extracted = integraciones.extraer_campo_adicional(
        JPEG_BYTES, "nombre del paciente", result, entidades_validadas=validated
    )

    assert extracted == {"nombre del paciente": "Amit Singh Jr."}
    assert [call[0] for call in client.calls] == ["answer_question"]
    # La consulta usa el JSON validado y no lleva la imagen.
    assert client.calls[0][1]["entities"] == validated


def test_campo_adicional_sin_correcciones_no_consulta_el_json(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result, _ = _corrected_bill()

    integraciones.extraer_campo_adicional(
        JPEG_BYTES,
        "número de habitación",
        result,
        entidades_validadas=result["entities"],
    )

    assert [call[0] for call in client.calls] == ["extract_additional_field"]


def test_campo_adicional_pedido_por_su_ruta_no_llama_al_modelo(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result, validated = _corrected_bill()

    extracted = integraciones.extraer_campo_adicional(
        JPEG_BYTES, "Patient.Name", result, entidades_validadas=validated
    )

    assert extracted == {"Patient.Name": "Amit Singh Jr."}
    assert client.calls == []


def test_campo_adicional_sin_correccion_conserva_lo_que_lee_el_modelo(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result, validated = _corrected_bill()

    extracted = integraciones.extraer_campo_adicional(
        JPEG_BYTES, "número de habitación", result, entidades_validadas=validated
    )

    assert extracted == {"número de habitación": "Habitación 12"}


def test_campo_adicional_vaciado_al_validar_no_devuelve_el_original(monkeypatch):
    client = FakeModelClient(
        additional_field_content='{"found":true,"value":"Amit Singh"}'
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result, _ = _corrected_bill()
    validated = {"patient": {"name": None}, "hospital": "Lilavati"}

    with pytest.raises(ErrorProcesamiento, match="sin dato"):
        integraciones.extraer_campo_adicional(
            JPEG_BYTES, "nombre del paciente", result, entidades_validadas=validated
        )


def _question_client(monkeypatch, fields):
    """Cliente simulado cuyo plan de consulta elige los campos de `fields`."""
    client = FakeModelClient(
        question_content=json.dumps({"action": "lookup", "fields": fields})
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    return client


def _validated_bill():
    """La factura con el MRN y los procedimientos corregidos por una persona."""
    return {
        **BILL,
        "patient": {**BILL["patient"], "mrn": "MRN-1039485"},
        "procedures": [{"desc": "Venipuncture", "cpt": "36415", "price": 15}],
    }


def _bill_result():
    return {
        "document_type": "bill",
        "entities": {**BILL, "patient": {**BILL["patient"], "mrn": "1039485"}},
        "additional_fields": {},
    }


MRN_CHANGE = {
    "field": "patient.mrn",
    "original": "1039485",
    "validated": "MRN-1039485",
}


def test_responder_pregunta_sin_json_validado_responde_con_el_del_modelo(monkeypatch):
    client = _question_client(
        monkeypatch, [{"source": "entities", "field": "patient.mrn"}]
    )
    result = _bill_result()

    answer = integraciones.responder_pregunta("¿Cuál es el MRN?", result)

    context = client.calls[0][1]
    assert set(context) == {"document_type", "entities", "additional_fields"}
    assert context["entities"] == result["entities"]
    assert answer["answer"] == "El valor de `patient.mrn` es 1039485."
    assert answer["evidence"] == [
        {"source": "entities", "field": "patient.mrn", "value": "1039485"}
    ]


def test_responder_pregunta_envia_solo_el_json_validado(monkeypatch):
    client = _question_client(
        monkeypatch, [{"source": "entities", "field": "patient.mrn"}]
    )
    result = _bill_result()
    validated = _validated_bill()

    integraciones.responder_pregunta("¿Cuál es el MRN?", result, None, validated)

    context = client.calls[0][1]
    assert set(context) == {"document_type", "entities", "additional_fields"}
    assert context["entities"] == validated
    # Ni el JSON del modelo ni sus cambios viajan a Groq, que solo elige rutas.
    assert '"1039485"' not in json.dumps(context)
    assert result["entities"]["patient"]["mrn"] == "1039485"


def test_responder_pregunta_avisa_del_dato_corregido_por_una_persona(monkeypatch):
    _question_client(monkeypatch, [{"source": "entities", "field": "patient.mrn"}])

    answer = integraciones.responder_pregunta(
        "¿Cuál es el MRN?", _bill_result(), None, _validated_bill()
    )

    assert answer["status"] == "answered"
    assert answer["answer"] == (
        "El valor de `patient.mrn` es MRN-1039485. Una persona corrigió "
        "`patient.mrn`; el modelo había extraído 1039485."
    )
    assert answer["evidence"] == [
        {
            "source": "entities",
            "field": "patient.mrn",
            "value": "MRN-1039485",
            "changes": [MRN_CHANGE],
        }
    ]


def test_responder_pregunta_sin_cambios_no_avisa(monkeypatch):
    _question_client(monkeypatch, [{"source": "entities", "field": "patient.mrn"}])
    result = _bill_result()

    answer = integraciones.responder_pregunta(
        "¿Cuál es el MRN?", result, None, result["entities"]
    )

    assert answer["answer"] == "El valor de `patient.mrn` es 1039485."
    assert "changes" not in answer["evidence"][0]


def test_responder_pregunta_marca_las_evidencias_de_campos_cambiados(monkeypatch):
    _question_client(
        monkeypatch,
        [
            {"source": "entities", "field": "patient.mrn"},
            {"source": "entities", "field": "procedures.0.desc"},
            {"source": "entities", "field": "patient"},
            {"source": "entities", "field": "hospital.name"},
            {"source": "metadata", "field": "document_type"},
        ],
    )
    validated = _validated_bill()

    answer = integraciones.responder_pregunta(
        "¿Qué se ha corregido?", _bill_result(), None, validated
    )

    procedures_change = {
        "field": "procedures",
        "original": BILL["procedures"],
        "validated": validated["procedures"],
    }
    mrn, procedure, patient, hospital, metadata = answer["evidence"]
    assert mrn["value"] == "MRN-1039485"
    assert mrn["changes"] == [MRN_CHANGE]
    assert procedure["value"] == "Venipuncture"
    assert procedure["changes"] == [procedures_change]
    assert patient["changes"] == [MRN_CHANGE]
    assert "changes" not in hospital
    assert "changes" not in metadata
    # Cada cambio se menciona una vez, aunque lo compartan dos evidencias.
    assert answer["answer"].count("Una persona corrigió `patient.mrn`") == 1
    assert answer["answer"].count("Una persona corrigió `procedures`") == 1


def test_responder_pregunta_avisa_si_el_modelo_no_habia_extraido_el_dato(monkeypatch):
    _question_client(monkeypatch, [{"source": "entities", "field": "patient.mrn"}])
    result = _bill_result()
    result["entities"]["patient"]["mrn"] = None

    answer = integraciones.responder_pregunta(
        "¿Cuál es el MRN?", result, None, _validated_bill()
    )

    assert answer["answer"].endswith(
        "Una persona corrigió `patient.mrn`; el modelo no había extraído ningún valor."
    )


def test_responder_pregunta_avisa_si_una_persona_vacio_el_dato(monkeypatch):
    _question_client(monkeypatch, [{"source": "entities", "field": "patient.mrn"}])
    result = _bill_result()
    validated = {**BILL, "patient": {**BILL["patient"], "mrn": None}}

    answer = integraciones.responder_pregunta(
        "¿Cuál es el MRN?", result, None, validated
    )

    assert answer["status"] == "missing"
    assert answer["evidence"] == []
    assert answer["answer"].endswith(
        "Una persona corrigió `patient.mrn`; el modelo había extraído 1039485."
    )


class FailingModelClient:
    """Cliente cuyas llamadas fallan con `error`, como lo haría `ModelClient`."""

    def __init__(self, error):
        self.error = error

    def answer_question(self, *_args):
        raise self.error

    def extract_additional_field(self, *_args):
        raise self.error


RATE_LIMIT = ModelError(
    "Error code: 429 - Rate limit reached for model",
    kind="cuota",
    status_code=429,
    error_code="rate_limit_exceeded",
)
PROCESSED_BILL = {
    "document_type": "bill",
    "entities": {"hospital": "Hospital Central"},
    "additional_fields": {},
}


def test_error_de_consulta_conserva_los_datos_del_fallo_de_groq(monkeypatch):
    monkeypatch.setattr(
        integraciones, "_model_client", lambda: FailingModelClient(RATE_LIMIT)
    )

    with pytest.raises(ErrorProcesamiento) as raised:
        integraciones.responder_pregunta("¿Qué hospital?", PROCESSED_BILL)

    error = raised.value
    assert (error.etapa, error.kind, error.status_code, error.error_code) == (
        STAGE_QUESTION,
        "cuota",
        429,
        "rate_limit_exceeded",
    )
    assert "Rate limit" in str(error)
    assert error.message.problem.startswith("No se ha podido responder a la pregunta")
    assert "Rate limit" not in error.message.problem + error.message.action


def test_error_de_campo_adicional_conserva_los_datos_del_fallo_de_groq(monkeypatch):
    failure = ModelError("Service unavailable", kind="api", status_code=503)
    monkeypatch.setattr(
        integraciones, "_model_client", lambda: FailingModelClient(failure)
    )

    with pytest.raises(ErrorProcesamiento) as raised:
        integraciones.extraer_campo_adicional(JPEG_BYTES, "habitación", PROCESSED_BILL)

    error = raised.value
    assert (error.etapa, error.kind, error.status_code) == (
        STAGE_ADDITIONAL_FIELD,
        "api",
        503,
    )
    assert "Extraer campo de la imagen" in error.message.action


@pytest.mark.parametrize(
    ("call", "expected_kind"),
    [
        (
            lambda: integraciones.responder_pregunta("   ", PROCESSED_BILL),
            KIND_EMPTY_QUESTION,
        ),
        (
            lambda: integraciones.responder_pregunta("¿Qué hospital?", None),
            KIND_NO_DOCUMENT,
        ),
        (
            lambda: integraciones.extraer_campo_adicional(
                JPEG_BYTES, "  ", PROCESSED_BILL
            ),
            KIND_EMPTY_FIELD_NAME,
        ),
        (
            lambda: integraciones.extraer_campo_adicional(JPEG_BYTES, "sala", None),
            KIND_NO_DOCUMENT,
        ),
        (
            lambda: integraciones.extraer_campo_adicional(
                b"not an image", "sala", PROCESSED_BILL
            ),
            KIND_IMAGE,
        ),
    ],
)
def test_fallos_detectados_sin_groq_llevan_su_motivo(call, expected_kind):
    with pytest.raises(ErrorProcesamiento) as raised:
        call()

    assert raised.value.kind == expected_kind
    assert "error inesperado" not in raised.value.message.problem


def test_respuesta_de_consulta_ilegible_tiene_mensaje_propio(monkeypatch):
    client = FakeModelClient(question_content="esto no es JSON")
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento) as raised:
        integraciones.responder_pregunta("¿Qué hospital?", PROCESSED_BILL)

    assert raised.value.kind == KIND_INVALID_RESPONSE
    assert "no se puede usar" in raised.value.message.problem


def test_campo_no_encontrado_tiene_mensaje_propio(monkeypatch):
    client = FakeModelClient(additional_field_content='{"found":false,"value":null}')
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento) as raised:
        integraciones.extraer_campo_adicional(JPEG_BYTES, "sala", PROCESSED_BILL)

    assert raised.value.kind == KIND_FIELD_NOT_FOUND
    assert "no ha encontrado ese campo" in raised.value.message.problem


def test_configuracion_ausente_se_explica_en_castellano(monkeypatch):
    def missing_configuration(cls):
        raise RuntimeError("Falta configurar GROQ_API_KEY.")

    monkeypatch.setattr(ModelClient, "from_env", classmethod(missing_configuration))
    integraciones._model_client.cache_clear()

    with pytest.raises(ErrorProcesamiento) as raised:
        integraciones.responder_pregunta("¿Qué hospital?", PROCESSED_BILL)

    assert raised.value.kind == KIND_CONFIGURATION
    assert "GROQ_API_KEY" in raised.value.message.action


def test_campo_adicional_validado_se_cita_como_corregido_en_la_respuesta():
    client = FakeModelClient(
        question_content=(
            '{"status":"answered","answer":"x","evidence":['
            '{"source":"additional_fields","field":"nombre del hospital"}]}'
        )
    )
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Lilavati"},
        "additional_fields": {"nombre del hospital": "Alvaro"},
    }

    answer = integraciones.responder_pregunta(
        "nombre del hospital",
        result,
        None,
        result["entities"],
        model_client=client,
        campos_adicionales_validados={"nombre del hospital": "Álvaro Cunqueiro"},
    )

    evidence = answer["evidence"][0]
    assert evidence["value"] == "Álvaro Cunqueiro"
    assert evidence["changes"] == [
        {
            "field": "additional_fields.nombre del hospital",
            "original": "Alvaro",
            "validated": "Álvaro Cunqueiro",
        }
    ]
    assert (
        "Una persona corrigió `additional_fields.nombre del hospital`"
        in (answer["answer"])
    )


def test_campo_adicional_guardado_no_vuelve_a_leer_la_imagen(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": {"hospital": "Hospital Central"},
        "additional_fields": {},
    }

    extracted = integraciones.extraer_campo_adicional(
        JPEG_BYTES,
        "NOMBRE DEL HOSPITAL",
        result,
        campos_adicionales={"nombre del hospital": "Lilavati"},
    )

    assert extracted == {"nombre del hospital": "Lilavati"}
    assert client.calls == []


class OcrFieldClient(FakeModelClient):
    def extract_additional_field_from_ocr(self, profile_name, ocr_blocks, field_name):
        self.calls.append(
            ("extract_additional_field_from_ocr", profile_name, ocr_blocks, field_name)
        )
        return ModelResponse(self.additional_field_content, 0.1, 10, 2, 1)


PROFILE_RESULT = {
    "document_type": "account-document",
    "profile_id": "account-document",
    "profile_name": "Documento de cuenta",
    "entities": {"account": {"owner": "Alex"}},
    "additional_fields": {},
}
OCR_BLOCKS = [{"block_id": "p1-b1", "page": 1, "text": "IBAN ES12 3456"}]


def test_campo_adicional_con_perfil_se_busca_en_el_ocr():
    client = OcrFieldClient(additional_field_content='{"found":true,"value":"ES12"}')

    extracted = integraciones.extraer_campo_adicional_con_perfil(
        OCR_BLOCKS, "IBAN", PROFILE_RESULT, model_client=client
    )

    assert extracted == {"IBAN": "ES12"}
    assert client.calls == [
        ("extract_additional_field_from_ocr", "Documento de cuenta", OCR_BLOCKS, "IBAN")
    ]


def test_campo_adicional_con_perfil_respeta_lo_ya_editado():
    client = OcrFieldClient()

    extracted = integraciones.extraer_campo_adicional_con_perfil(
        OCR_BLOCKS,
        "iban",
        PROFILE_RESULT,
        model_client=client,
        campos_adicionales={"IBAN": "ES99 corregido"},
    )

    assert extracted == {"IBAN": "ES99 corregido"}
    assert client.calls == []


def test_campo_adicional_con_perfil_sin_ocr_explica_que_falta_el_texto():
    with pytest.raises(ErrorProcesamiento, match="OCR") as error:
        integraciones.extraer_campo_adicional_con_perfil(
            [], "IBAN", PROFILE_RESULT, model_client=OcrFieldClient()
        )

    assert error.value.kind == KIND_NO_DOCUMENT


def test_campo_adicional_con_perfil_no_encontrado_informa_del_campo():
    client = OcrFieldClient(additional_field_content='{"found":false,"value":null}')

    with pytest.raises(ErrorProcesamiento, match="No se encontró el campo"):
        integraciones.extraer_campo_adicional_con_perfil(
            OCR_BLOCKS, "BIC", PROFILE_RESULT, model_client=client
        )


class FakeDetectionClient:
    def __init__(self, content=None, error=None):
        self.content = content
        self.error = error
        self.calls = []

    def detect_profile(self, profiles, blocks):
        self.calls.append((profiles, blocks))
        if self.error:
            raise self.error
        return ModelResponse(self.content, 0.1, 10, 2, 1)


_BANK = DocumentProfile(
    id="bank-statement",
    name="Extracto bancario",
    description="Movimientos de una cuenta",
    fields=(ProfileField(path="account.owner"),),
)
_INVOICE = DocumentProfile(
    id="invoice",
    name="Factura",
    description="Factura de venta",
    fields=(ProfileField(path="total", type="number"),),
)


def test_detectar_perfil_devuelve_el_perfil_que_elige_el_modelo():
    client = FakeDetectionClient('{"profile_id": "invoice"}')
    blocks = [{"block_id": "p1-b1", "text": "FACTURA"}]

    profile = detectar_perfil(client, [_BANK, _INVOICE], blocks)

    assert profile == _INVOICE
    assert client.calls == [([_BANK, _INVOICE], blocks)]


def test_detectar_perfil_devuelve_none_si_ninguno_encaja():
    client = FakeDetectionClient('{"profile_id": null}')

    assert detectar_perfil(client, [_BANK], []) is None


def test_detectar_perfil_ignora_un_id_que_no_existe():
    client = FakeDetectionClient('{"profile_id": "inventado"}')

    assert detectar_perfil(client, [_BANK, _INVOICE], []) is None


def test_detectar_perfil_sin_perfiles_no_llama_al_modelo():
    client = FakeDetectionClient('{"profile_id": "invoice"}')

    assert detectar_perfil(client, [], []) is None
    assert client.calls == []


def test_detectar_perfil_traduce_los_errores_del_modelo():
    with pytest.raises(ErrorProcesamiento, match="detección de perfil"):
        detectar_perfil(FakeDetectionClient(error=ModelError("caído")), [_BANK], [])
    with pytest.raises(ErrorProcesamiento, match="JSON válido"):
        detectar_perfil(FakeDetectionClient("no es json"), [_BANK], [])
