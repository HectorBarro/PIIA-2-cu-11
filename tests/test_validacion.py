"""Pruebas de la validación con JSON escritos a partir de los esquemas, sin red."""

import json

import pytest

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)
from procesamiento_documental.validacion import ValidationResult, validate_extraction


def _bill():
    return {
        "hospital": {
            "name": "General Hospital",
            "address": "1 Main Street",
            "npi": "1234567890",
        },
        "patient": {"name": "Jane Doe", "dob": "1978-11-03", "mrn": "MRN-1"},
        "diagnosis": "Appendicitis",
        "icd_10": "K35.80",
        "procedures": [
            {"desc": "Appendectomy", "cpt": "0260", "price": 1200.5},
            {"desc": "Blood test", "cpt": "80050", "price": 80},
        ],
        "insurance": "Acme Health",
        "financials": {
            "total_charges": 1280.5,
            "insurance_adjustment": 300,
            "patient_responsibility": 980.5,
        },
    }


def _discharge_summary():
    return {
        "hospital": {"name": "General Hospital"},
        "patient": {"name": "Jane Doe", "dob": "1978-11-03", "mrn": "MRN-1"},
        "diagnosis": "Appendicitis",
        "icd_10": "K35.80",
        "hospital_course": "Uneventful recovery.",
        "procedures": [{"desc": "Appendectomy"}, {"desc": "Blood test"}],
        "medications": ["Ibuprofen 400 mg"],
    }


def _validate_discharge_summary(data):
    return validate_extraction(DOCUMENT_TYPE_DISCHARGE_SUMMARY, json.dumps(data))


def _validate_bill(data):
    return validate_extraction(DOCUMENT_TYPE_BILL, json.dumps(data))


def test_complete_bill_is_valid():
    data = _bill()

    result = _validate_bill(data)

    assert result == ValidationResult(True, data, [], [])


def test_truncated_output_is_not_json():
    content = '{"hospital_visit_phr":[{"hospital":[{"hospital":['

    result = validate_extraction(DOCUMENT_TYPE_BILL, content)

    assert not result.is_valid
    assert result.data is None
    assert len(result.errors) == 1
    assert result.missing_fields == []


def test_missing_key_is_named_by_its_own_path():
    data = _bill()
    del data["insurance"]

    result = _validate_bill(data)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].startswith("insurance: ")


def test_each_missing_key_has_one_error():
    data = _bill()
    del data["insurance"], data["patient"]["dob"], data["patient"]["mrn"]

    result = _validate_bill(data)

    assert sorted(error.split(":")[0] for error in result.errors) == [
        "insurance",
        "patient.dob",
        "patient.mrn",
    ]


def test_extra_key_is_named_by_its_own_path():
    data = _bill()
    data["notes"] = "extra"
    data["hospital"]["ward"] = "B"

    result = _validate_bill(data)

    assert not result.is_valid
    assert sorted(error.split(":")[0] for error in result.errors) == [
        "hospital.ward",
        "notes",
    ]


def test_wrong_type_names_the_nested_field():
    data = _bill()
    data["financials"]["total_charges"] = "1508"

    result = _validate_bill(data)

    assert not result.is_valid
    assert len(result.errors) == 1
    assert result.errors[0].startswith("financials.total_charges: '1508' is not of")


def test_wrong_type_in_a_list_uses_the_index():
    data = _bill()
    data["procedures"][1]["price"] = "abc"

    result = _validate_bill(data)

    assert result.errors[0].startswith("procedures[1].price: ")


@pytest.mark.parametrize("dob", ["03/11/1978", "19781103"])
def test_date_outside_iso_format_is_invalid(dob):
    data = _bill()
    data["patient"]["dob"] = dob

    result = _validate_bill(data)

    assert not result.is_valid
    assert result.errors[0].startswith("patient.dob: ")


def test_null_and_empty_list_are_missing_but_valid():
    data = _bill()
    data["patient"]["dob"] = None
    data["procedures"] = []

    result = _validate_bill(data)

    assert result.is_valid
    assert result.errors == []
    assert result.missing_fields == ["patient.dob", "procedures"]


def test_null_item_of_a_list_is_missing():
    data = _discharge_summary()
    data["medications"] = [None, "Ibuprofen 400 mg"]

    assert _validate_discharge_summary(data).missing_fields == ["medications[0]"]


def test_missing_fields_are_listed_even_if_invalid():
    data = _bill()
    data["insurance"] = None
    data["notes"] = "extra"

    result = _validate_bill(data)

    assert not result.is_valid
    assert result.data == data
    assert result.missing_fields == ["insurance"]


def test_unknown_document_type_raises():
    with pytest.raises(ValueError, match="invoice"):
        validate_extraction("invoice", json.dumps(_bill()))


@pytest.mark.parametrize("content", ["[1, 2]", '"text"', "null", "3"])
def test_json_that_is_not_an_object_has_no_data(content):
    result = validate_extraction(DOCUMENT_TYPE_BILL, content)

    assert not result.is_valid
    assert result.data is None
    assert len(result.errors) == 1


@pytest.mark.parametrize(
    "content",
    [
        "",
        '{"total": NaN}',
        '{"total": Infinity}',
        "1" * 5000,  # Python limita los dígitos de un entero con otro ValueError.
        "[" * 100_000,
        '{"a":' * 2_000 + "1" + "}" * 2_000,
        '{"diagnosis":' + "[" * 2_000 + "]" * 2_000 + "}",
    ],
    # Un contenido tan largo no cabe como nombre del caso en Windows.
    ids=[
        "empty",
        "nan",
        "infinity",
        "huge_integer",
        "truncated_nesting",
        "deep_object",
        "deep_value",
    ],
)
def test_degenerate_output_does_not_raise(content):
    result = validate_extraction(DOCUMENT_TYPE_BILL, content)

    assert not result.is_valid
    assert result.data is None
    assert len(result.errors) == 1


def test_discharge_summary_without_hospital_course_is_invalid():
    data = _discharge_summary()
    del data["hospital_course"]

    result = _validate_discharge_summary(data)

    assert not result.is_valid
    assert result.errors[0].startswith("hospital_course: ")


def test_bill_with_hospital_course_is_invalid():
    result = _validate_bill({**_bill(), "hospital_course": "Uneventful recovery."})

    assert not result.is_valid
    assert result.errors[0].startswith("hospital_course: ")


def test_each_type_rejects_the_fields_of_the_other():
    bill_errors = _validate_bill({**_bill(), "medications": []}).errors
    summary_errors = _validate_discharge_summary(
        {**_discharge_summary(), "insurance": "Acme Health"}
    ).errors

    assert [error.split(":")[0] for error in bill_errors] == ["medications"]
    assert [error.split(":")[0] for error in summary_errors] == ["insurance"]


def test_discharge_summary_lists_missing_fields_in_key_order():
    data = _discharge_summary()
    data["patient"]["mrn"] = None
    data["procedures"][1]["desc"] = None
    data["medications"] = []

    result = _validate_discharge_summary(data)

    assert result.is_valid
    assert result.missing_fields == [
        "patient.mrn",
        "procedures[1].desc",
        "medications",
    ]
