"""Pruebas de los cambios entre el JSON del modelo y el validado, sin red."""

import copy

import pytest

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)
from procesamiento_documental.revision import entity_changes
from procesamiento_documental.tablas import entities_to_tables, tables_to_entities


def _bill():
    return {
        "hospital": {"name": "General Hospital", "address": None, "npi": "0012345678"},
        "patient": {"name": "Jane Doe", "dob": None, "mrn": "1039485"},
        "diagnosis": "Appendicitis",
        "icd_10": "K35.80",
        "procedures": [
            {"desc": "Appendectomy", "cpt": "0260", "price": 1200.5},
            {"desc": "Blood test", "cpt": "80050", "price": 80},
        ],
        "insurance": "Acme Health",
        "financials": {
            "total_charges": 243,
            "insurance_adjustment": None,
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
        "procedures": [{"desc": "Appendectomy"}],
        "medications": None,
    }


def test_equal_documents_have_no_changes():
    assert entity_changes(_bill(), _bill()) == []


def test_changed_field_gives_its_path_and_both_values():
    validated = _bill()
    validated["patient"]["mrn"] = "MRN-1039485"

    assert entity_changes(_bill(), validated) == [
        {"field": "patient.mrn", "original": "1039485", "validated": "MRN-1039485"}
    ]


def test_filling_and_emptying_a_field_are_changes():
    validated = _bill()
    validated["patient"]["dob"] = "1978-11-03"
    validated["insurance"] = None

    assert entity_changes(_bill(), validated) == [
        {"field": "patient.dob", "original": None, "validated": "1978-11-03"},
        {"field": "insurance", "original": "Acme Health", "validated": None},
    ]


def test_exact_comparison_reports_case_and_spacing():
    validated = _bill()
    validated["diagnosis"] = "appendicitis"
    validated["insurance"] = "Acme  Health"

    changes = entity_changes(_bill(), validated)

    assert [change["field"] for change in changes] == ["diagnosis", "insurance"]


@pytest.mark.parametrize(
    "edit",
    [
        lambda procedures: procedures.append(
            {"desc": "IV Therapy", "cpt": None, "price": None}
        ),
        lambda procedures: procedures.pop(0),
        lambda procedures: procedures[1].update(price=85),
        lambda procedures: procedures.append(
            {"desc": None, "cpt": None, "price": None}
        ),
    ],
    ids=["added", "deleted", "modified", "blank row added"],
)
def test_list_is_compared_whole(edit):
    original = _bill()
    validated = copy.deepcopy(original)
    edit(validated["procedures"])

    assert entity_changes(original, validated) == [
        {
            "field": "procedures",
            "original": original["procedures"],
            "validated": validated["procedures"],
        }
    ]


def test_emptied_list_is_a_change():
    validated = {**_bill(), "procedures": None}

    changes = entity_changes(_bill(), validated)

    assert [change["field"] for change in changes] == ["procedures"]
    assert changes[0]["validated"] is None


def test_forms_of_no_data_are_the_same_value():
    original = {
        "a": None,
        "b": [],
        "c": "  ",
        "d": 243,
        "list": [{"cpt": "", "price": 243}],
    }
    validated = {
        "a": "",
        "b": None,
        "d": 243.0,
        "e": None,
        "list": [{"cpt": None, "price": 243.0}],
    }

    assert entity_changes(original, validated) == []


def test_key_missing_on_one_side_is_a_change_when_the_other_has_data():
    assert entity_changes({"a": "x"}, {"b": "y"}) == [
        {"field": "b", "original": None, "validated": "y"},
        {"field": "a", "original": "x", "validated": None},
    ]


@pytest.mark.parametrize(
    ("document_type", "example"),
    [
        (DOCUMENT_TYPE_BILL, _bill()),
        (DOCUMENT_TYPE_BILL, {**_bill(), "procedures": []}),
        (DOCUMENT_TYPE_DISCHARGE_SUMMARY, _discharge_summary()),
    ],
)
def test_tables_round_trip_is_not_a_change(document_type, example):
    rebuilt = tables_to_entities(
        document_type, entities_to_tables(document_type, example)
    )

    assert entity_changes(example, rebuilt) == []
