"""Pruebas locales del planificador y la resolución de consultas del chat."""

import json

import pytest

from procesamiento_documental import integraciones
from procesamiento_documental.cliente import ModelResponse


class FakeQueryClient:
    def __init__(self, response: dict[str, object]) -> None:
        self.response = response
        self.calls = []

    def answer_question(self, context, question, history):
        self.calls.append((context, question, history))
        return ModelResponse(json.dumps(self.response), 0.1, 10, 2, 1)


@pytest.fixture
def result():
    return {
        "document_type": "bill",
        "entities": {
            "hospital": {"name": "Hospital Central", "address": "1 Main Street"},
            "patient": {"name": "Amit Singh"},
        },
        "additional_fields": {},
    }


def test_query_plan_resolves_value_from_json_not_model_answer(monkeypatch, result):
    client = FakeQueryClient(
        {
            "action": "lookup",
            "fields": [{"source": "entities", "field": "patient.name"}],
        }
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    answer = integraciones.responder_pregunta(
        "¿Quién es el paciente?", result, [{"role": "user", "content": "¿El nombre?"}]
    )

    assert answer == {
        "status": "answered",
        "answer": "El valor de `patient.name` es Amit Singh.",
        "evidence": [
            {
                "source": "entities",
                "field": "patient.name",
                "value": "Amit Singh",
            }
        ],
    }
    assert client.calls[0][1] == "¿Quién es el paciente?"
    assert client.calls[0][2] == [{"role": "user", "content": "¿El nombre?"}]


def test_unique_short_field_name_resolves_to_full_nested_path(monkeypatch, result):
    client = FakeQueryClient(
        {
            "action": "lookup",
            "fields": [{"source": "entities", "field": "total_charges"}],
        }
    )
    result["entities"]["financials"] = {"total_charges": 1784}
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    answer = integraciones.responder_pregunta(
        "¿De cuánto dinero ha sido la factura?", result
    )

    assert answer == {
        "status": "answered",
        "answer": "El valor de `financials.total_charges` es 1784.",
        "evidence": [
            {
                "source": "entities",
                "field": "financials.total_charges",
                "value": 1784,
            }
        ],
    }


def test_short_field_name_with_multiple_matches_requests_clarification(
    monkeypatch, result
):
    client = FakeQueryClient(
        {
            "action": "lookup",
            "fields": [{"source": "entities", "field": "name"}],
        }
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    answer = integraciones.responder_pregunta("¿Cuál es el nombre?", result)

    assert answer["status"] == "clarification"
    assert "`hospital.name`" in answer["answer"]
    assert "`patient.name`" in answer["answer"]
    assert answer["evidence"] == []


@pytest.mark.parametrize(
    "entities",
    [
        {"patient": {"name": None}},
        {"patient": {}},
    ],
)
def test_missing_or_null_value_requests_clarification(monkeypatch, entities):
    client = FakeQueryClient(
        {
            "action": "lookup",
            "fields": [{"source": "entities", "field": "patient.name"}],
        }
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "bill",
        "entities": entities,
        "additional_fields": {},
    }

    answer = integraciones.responder_pregunta("¿Quién es el paciente?", result)

    assert answer["status"] == "missing"
    assert "`patient.name`" in answer["answer"]
    assert answer["evidence"] == []


def test_ambiguous_query_suggests_only_matching_json_fields(monkeypatch, result):
    client = FakeQueryClient(
        {
            "action": "clarify",
            "fields": [
                {"source": "entities", "field": "hospital.name"},
                {"source": "entities", "field": "hospital.address"},
                {"source": "entities", "field": "hospital.phone"},
            ],
        }
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    answer = integraciones.responder_pregunta("¿Qué dato del hospital?", result)

    assert answer["status"] == "clarification"
    assert "`hospital.name`" in answer["answer"]
    assert "`hospital.address`" in answer["answer"]
    assert "hospital.phone" not in answer["answer"]
    assert answer["evidence"] == []


def test_out_of_scope_query_uses_local_fixed_response(monkeypatch, result):
    client = FakeQueryClient({"action": "out_of_scope", "fields": []})
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    answer = integraciones.responder_pregunta("¿Qué tiempo hace hoy?", result)

    assert answer["status"] == "out_of_scope"
    assert "Solo puedo responder" in answer["answer"]
    assert answer["evidence"] == []


def test_summary_lists_values_from_json_and_empty_fields(monkeypatch):
    client = FakeQueryClient(
        {
            "action": "summary",
            # Rutas que el modelo no debería devolver: el resumen las ignora.
            "fields": [{"source": "entities", "field": "account_number"}],
        }
    )
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "extracto_bancario",
        "profile_name": "Extracto bancario",
        "entities": {
            "account_number": None,
            "owner": {"name": "Ana Pérez", "iban": ""},
            "statement_date": "2026-03-31",
            "transactions": [{"amount": 10}, {"amount": -5}],
            "tags": ["nómina", "hogar"],
        },
        "additional_fields": {"oficina": "Centro"},
    }

    answer = integraciones.responder_pregunta(
        "¿Qué me puedes contar sobre este documento?", result
    )

    assert answer["status"] == "answered"
    assert answer["answer"] == (
        "Es un documento de tipo **Extracto bancario** (`extracto_bancario`). "
        "Sus datos principales son:\n\n"
        "- `owner.name`: Ana Pérez\n"
        "- `statement_date`: 2026-03-31\n"
        "- `transactions`: 2 elementos\n"
        "- `tags`: nómina, hogar\n"
        "- `additional_fields.oficina`: Centro\n\n"
        "Sin dato: `account_number`, `owner.iban`."
    )
    assert [(item["source"], item["field"]) for item in answer["evidence"]] == [
        ("entities", "owner.name"),
        ("entities", "statement_date"),
        ("entities", "transactions"),
        ("entities", "tags"),
        ("additional_fields", "oficina"),
    ]
    assert answer["evidence"][2]["value"] == [{"amount": 10}, {"amount": -5}]


def test_summary_caps_listed_fields_but_keeps_all_evidence(monkeypatch):
    client = FakeQueryClient({"action": "summary", "fields": []})
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    entities = {f"field_{index:02d}": f"valor {index}" for index in range(15)}
    entities["notes"] = "x" * 200
    result = {"document_type": "generic", "entities": entities}

    answer = integraciones.responder_pregunta("Resúmeme el documento", result)

    assert "- `field_11`: valor 11" in answer["answer"]
    assert "field_12" not in answer["answer"]
    assert "- … y 4 campos más, todos en «Referencias»." in answer["answer"]
    assert len(answer["evidence"]) == 16
    assert answer["evidence"][-1]["value"] == "x" * 200


def test_summary_of_empty_document_says_there_is_no_data(monkeypatch):
    client = FakeQueryClient({"action": "summary", "fields": []})
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    result = {
        "document_type": "generic",
        "entities": {"account_number": None, "transactions": []},
    }

    answer = integraciones.responder_pregunta("¿Qué hay en el documento?", result)

    assert answer == {
        "status": "answered",
        "answer": (
            "Es un documento de tipo `generic`, sin datos extraídos.\n\n"
            "Sin dato: `account_number`, `transactions`."
        ),
        "evidence": [],
    }


def test_summary_uses_validated_json_and_mentions_corrections(monkeypatch, result):
    client = FakeQueryClient({"action": "summary", "fields": []})
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)
    validated = {
        "hospital": {"name": "Hospital Norte", "address": "1 Main Street"},
        "patient": {"name": "Amit Singh"},
    }

    answer = integraciones.responder_pregunta(
        "¿Qué me cuentas del documento?", result, entidades_validadas=validated
    )

    assert "- `hospital.name`: Hospital Norte" in answer["answer"]
    assert answer["answer"].endswith(
        "Una persona corrigió `hospital.name`; el modelo había extraído "
        "Hospital Central."
    )
    assert answer["evidence"][0]["changes"] == [
        {
            "field": "hospital.name",
            "original": "Hospital Central",
            "validated": "Hospital Norte",
        }
    ]
