"""Pruebas de la tubería de un documento con respuestas simuladas de Groq, sin red."""

import json

import httpx
from conftest import _client, _completion

from procesamiento_documental.pipeline import (
    STAGE_CLASSIFICATION,
    STAGE_EXTRACTION,
    normalize_extraction,
    process_document,
)
from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)

IMAGE_URL = "data:image/jpeg;base64,AAAA"
BILL_CLASSIFICATION = '{"document_type": "bill"}'
BILL = {
    "hospital": {"name": "Lilavati Hospital", "address": None, "npi": None},
    "patient": {"name": "Amit Singh", "dob": "1980-01-31", "mrn": None},
    "diagnosis": None,
    "icd_10": None,
    "procedures": [{"desc": "X-ray", "cpt": "71045", "price": 120.5}],
    "insurance": None,
    "financials": {
        "total_charges": 120.5,
        "insurance_adjustment": None,
        "patient_responsibility": None,
    },
}


def test_valid_extraction_returns_type_responses_and_validation():
    requests = []
    client = _client(
        [_completion(BILL_CLASSIFICATION), _completion(json.dumps(BILL))], requests
    )

    result = process_document(client, IMAGE_URL)

    assert result.document_type == DOCUMENT_TYPE_BILL
    assert result.classification.content == BILL_CLASSIFICATION
    assert result.extraction.content == json.dumps(BILL)
    assert result.validation.is_valid
    assert result.validation.data == BILL
    assert (result.error, result.error_stage) == (None, None)
    assert result.attempts == 2
    assert [request["temperature"] for request in requests] == [0, 0]


def test_invalid_classification_skips_extraction():
    requests = []
    client = _client([_completion('{"document_type": "invoice"}')], requests)

    result = process_document(client, IMAGE_URL)

    assert result.error_stage == STAGE_CLASSIFICATION
    assert "document_type" in result.error
    assert result.document_type is None
    assert result.classification is None
    assert result.extraction is None
    assert result.validation is None
    assert len(requests) == 1


def test_rejected_extraction_returns_error_without_raising():
    requests = []
    rejection = httpx.Response(
        400,
        json={
            "error": {
                "message": "Generated JSON does not match the expected schema.",
                "type": "invalid_request_error",
                "code": "json_validate_failed",
                "failed_generation": '{"hospital:name": "Lila',
            }
        },
    )
    client = _client([_completion(BILL_CLASSIFICATION), rejection], requests)

    result = process_document(client, IMAGE_URL)

    assert result.error_stage == STAGE_EXTRACTION
    assert "json_validate_failed" in result.error
    assert result.failed_generation == '{"hospital:name": "Lila'
    assert (result.error_status_code, result.error_code) == (
        400,
        "json_validate_failed",
    )
    assert result.document_type == DOCUMENT_TYPE_BILL
    assert result.classification.content == BILL_CLASSIFICATION
    assert result.extraction is None
    assert result.validation is None
    assert result.attempts == 2
    assert len(requests) == 2


def test_extraction_that_breaks_the_schema_is_not_an_error():
    client = _client(
        [_completion(BILL_CLASSIFICATION), _completion('{"hospital": null}')], []
    )

    result = process_document(client, IMAGE_URL)

    assert result.error is None
    assert result.extraction.content == '{"hospital": null}'
    assert not result.validation.is_valid


def test_negative_insurance_adjustment_is_stored_as_positive():
    bill = {**BILL, "financials": {**BILL["financials"], "insurance_adjustment": -90.5}}
    client = _client(
        [_completion(BILL_CLASSIFICATION), _completion(json.dumps(bill))], []
    )

    result = process_document(client, IMAGE_URL)

    assert result.validation.is_valid
    assert result.validation.data["financials"]["insurance_adjustment"] == 90.5
    # La respuesta en bruto del modelo no se toca.
    assert result.extraction.content == json.dumps(bill)


def test_normalize_extraction_leaves_other_values_untouched():
    assert normalize_extraction(DOCUMENT_TYPE_BILL, BILL) == BILL
    assert normalize_extraction(DOCUMENT_TYPE_BILL, {"hospital": None}) == {
        "hospital": None
    }
    weird = {"financials": {"insurance_adjustment": "-90"}}
    assert normalize_extraction(DOCUMENT_TYPE_BILL, weird) == weird
    assert normalize_extraction(DOCUMENT_TYPE_BILL, {"financials": None}) == {
        "financials": None
    }


def test_bill_procedures_with_comma_are_not_split():
    bill = {"procedures": [{"desc": "Electrocardiogram, Routine ECG", "price": 1}]}

    assert normalize_extraction(DOCUMENT_TYPE_BILL, bill) == bill


def _summary_procedures(*descs):
    data = {"procedures": [{"desc": desc} for desc in descs]}
    result = normalize_extraction(DOCUMENT_TYPE_DISCHARGE_SUMMARY, data)
    return [item["desc"] for item in result["procedures"]]


def test_summary_procedures_joined_by_the_model_are_split():
    assert _summary_procedures(
        "Venipuncture",
        "Room and Board - Semi-Private, Emergency Room Level 3, IV Therapy",
    ) == [
        "Venipuncture",
        "Room and Board - Semi-Private",
        "Emergency Room Level 3",
        "IV Therapy",
    ]


def test_summary_procedure_with_comma_in_its_name_is_kept_or_rejoined():
    assert _summary_procedures(
        "Pharmacy Services, Office Visit, Est Patient", "Spirometry"
    ) == ["Pharmacy Services", "Office Visit, Est Patient", "Spirometry"]
    # El modelo lo partió en dos objetos.
    assert _summary_procedures("Office Visit", "Est Patient", "IV Therapy") == [
        "Office Visit, Est Patient",
        "IV Therapy",
    ]
    assert _summary_procedures("chest x-ray,  1 view") == ["Chest X-Ray, 1 View"]


def test_summary_procedures_that_are_not_text_are_kept():
    data = {"procedures": [{"desc": None}, "IV Therapy", {"desc": "Spirometry"}]}
    result = normalize_extraction(DOCUMENT_TYPE_DISCHARGE_SUMMARY, data)

    assert result["procedures"] == data["procedures"]
    assert (
        normalize_extraction(DOCUMENT_TYPE_DISCHARGE_SUMMARY, {"procedures": None})[
            "procedures"
        ]
        is None
    )
