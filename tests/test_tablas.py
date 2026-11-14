"""Pruebas de la conversión del JSON de extracción a tablas, sin red."""

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)
from procesamiento_documental.tablas import entities_to_tables


def _bill():
    return {
        "hospital": {
            "name": "General Hospital",
            "address": "1 Main Street",
            "npi": "1234567890",
        },
        "patient": {"name": "Jane Doe", "dob": None, "mrn": "MRN-1"},
        "diagnosis": "Appendicitis",
        "icd_10": "K35.80",
        "procedures": [
            {"desc": "Appendectomy", "cpt": "0260", "price": 1200.5},
            {"desc": "Blood test", "cpt": "80050", "price": 80},
            {"desc": "IV Therapy", "cpt": None, "price": None},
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
        "medications": ["Ibuprofen 400 mg", "Paracetamol 1 g"],
    }


def test_bill_has_fields_and_procedures_but_no_medications():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, _bill())

    assert list(tables) == ["campos", "procedimientos"]
    assert len(tables["procedimientos"]) == 3
    assert list(tables["procedimientos"].columns) == ["desc", "cpt", "price"]
    assert tables["procedimientos"]["cpt"][0] == "0260"

    fields = dict(
        zip(tables["campos"]["campo"], tables["campos"]["valor"], strict=True)
    )
    assert fields["patient.name"] == "Jane Doe"
    assert fields["financials.total_charges"] == "1280.5"
    assert not any(field.startswith("procedures") for field in fields)


def test_null_field_keeps_its_row_with_an_empty_value():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, _bill())

    fields = dict(
        zip(tables["campos"]["campo"], tables["campos"]["valor"], strict=True)
    )
    assert fields["patient.dob"] == ""


def test_discharge_summary_has_medications_and_procedures_with_only_desc():
    tables = entities_to_tables(DOCUMENT_TYPE_DISCHARGE_SUMMARY, _discharge_summary())

    assert list(tables) == ["campos", "procedimientos", "medicamentos"]
    assert list(tables["procedimientos"].columns) == ["desc"]
    assert len(tables["procedimientos"]) == 2
    assert list(tables["medicamentos"]["medicamento"]) == [
        "Ibuprofen 400 mg",
        "Paracetamol 1 g",
    ]
    fields = set(tables["campos"]["campo"])
    assert "hospital_course" in fields
    assert not any(field.startswith(("procedures", "medications")) for field in fields)


def test_null_lists_give_empty_tables_that_keep_their_columns():
    bill = {**_bill(), "procedures": None}
    summary = {**_discharge_summary(), "medications": None}

    procedures = entities_to_tables(DOCUMENT_TYPE_BILL, bill)["procedimientos"]
    medications = entities_to_tables(DOCUMENT_TYPE_DISCHARGE_SUMMARY, summary)[
        "medicamentos"
    ]

    assert procedures.empty
    assert list(procedures.columns) == ["desc", "cpt", "price"]
    assert medications.empty
    assert list(medications.columns) == ["medicamento"]


def test_data_that_breaks_the_schema_does_not_raise():
    data = {"hospital": "General Hospital", "procedures": "none", "notes": ["a"]}

    tables = entities_to_tables(DOCUMENT_TYPE_BILL, data)

    assert tables["procedimientos"].empty
    assert list(tables["campos"]["campo"]) == ["hospital", "notes"]
    assert list(tables["campos"]["valor"]) == ["General Hospital", '["a"]']
