"""Pruebas de la conversión entre el JSON de extracción y sus tablas, sin red."""

import json

import pandas as pd

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)
from procesamiento_documental.tablas import (
    entities_to_tables,
    tables_to_entities,
    validate_tables,
)
from procesamiento_documental.validacion import validate_extraction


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


def _set_field(tables, field, value):
    """Escribe `value` en la fila `field` de la tabla de campos, como el editor."""
    fields = tables["campos"]
    fields.loc[fields["campo"] == field, "valor"] = value


def test_tables_give_back_the_same_bill():
    bill = _bill()

    tables = entities_to_tables(DOCUMENT_TYPE_BILL, bill)

    assert tables_to_entities(DOCUMENT_TYPE_BILL, tables) == bill


def test_tables_give_back_the_same_discharge_summary():
    summary = _discharge_summary()

    tables = entities_to_tables(DOCUMENT_TYPE_DISCHARGE_SUMMARY, summary)

    assert tables_to_entities(DOCUMENT_TYPE_DISCHARGE_SUMMARY, tables) == summary


def test_tables_give_back_null_lists_as_null():
    bill = {**_bill(), "procedures": None}
    summary = {**_discharge_summary(), "procedures": None, "medications": None}

    bill_tables = entities_to_tables(DOCUMENT_TYPE_BILL, bill)
    summary_tables = entities_to_tables(DOCUMENT_TYPE_DISCHARGE_SUMMARY, summary)

    assert tables_to_entities(DOCUMENT_TYPE_BILL, bill_tables) == bill
    assert (
        tables_to_entities(DOCUMENT_TYPE_DISCHARGE_SUMMARY, summary_tables) == summary
    )


def test_rebuilt_entities_are_valid_and_keep_the_schema_key_order():
    for document_type, example in (
        (DOCUMENT_TYPE_BILL, _bill()),
        (DOCUMENT_TYPE_DISCHARGE_SUMMARY, _discharge_summary()),
    ):
        tables = entities_to_tables(document_type, example)

        entities = tables_to_entities(document_type, tables)

        assert list(entities) == list(example)
        assert validate_extraction(document_type, json.dumps(entities)).is_valid


def test_table_without_rows_gives_null_not_an_empty_list():
    tables = entities_to_tables(DOCUMENT_TYPE_DISCHARGE_SUMMARY, _discharge_summary())
    tables["medicamentos"] = tables["medicamentos"].iloc[0:0]
    tables["procedimientos"] = tables["procedimientos"].iloc[0:0]

    entities = tables_to_entities(DOCUMENT_TYPE_DISCHARGE_SUMMARY, tables)

    assert entities["medications"] is None
    assert entities["procedures"] is None


def test_empty_cell_gives_null():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, _bill())
    _set_field(tables, "patient.name", "")
    _set_field(tables, "insurance", "   ")
    _set_field(tables, "financials.total_charges", None)
    tables["procedimientos"].loc[0, "cpt"] = None
    tables["procedimientos"].loc[1, "desc"] = ""
    tables["procedimientos"].loc[1, "price"] = None

    entities = tables_to_entities(DOCUMENT_TYPE_BILL, tables)

    assert entities["patient"]["name"] is None
    assert entities["insurance"] is None
    assert entities["financials"]["total_charges"] is None
    assert entities["procedures"][0]["cpt"] is None
    assert entities["procedures"][1]["desc"] is None
    assert entities["procedures"][1]["price"] is None
    assert validate_tables(DOCUMENT_TYPE_BILL, tables).is_valid


def test_number_written_as_text_gives_a_number():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, _bill())
    _set_field(tables, "financials.total_charges", "1508")
    _set_field(tables, "financials.insurance_adjustment", " 300.25 ")

    financials = tables_to_entities(DOCUMENT_TYPE_BILL, tables)["financials"]

    assert financials["total_charges"] == 1508
    assert isinstance(financials["total_charges"], int)
    assert financials["insurance_adjustment"] == 300.25


def test_codes_keep_their_leading_zeros():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, _bill())
    _set_field(tables, "hospital.npi", "0012345678")
    tables["procedimientos"].loc[1, "cpt"] = "00100"

    entities = tables_to_entities(DOCUMENT_TYPE_BILL, tables)

    assert entities["hospital"]["npi"] == "0012345678"
    assert entities["procedures"][0]["cpt"] == "0260"
    assert entities["procedures"][1]["cpt"] == "00100"


def test_value_that_cannot_be_converted_fails_validation_naming_its_field():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, _bill())
    # El editor entrega texto en una columna numérica cuando esta no tiene datos.
    tables["procedimientos"] = tables["procedimientos"].astype({"price": object})
    tables["procedimientos"].loc[0, "price"] = "abc"
    _set_field(tables, "financials.total_charges", "mil")
    _set_field(tables, "patient.dob", "03/11/1978")

    validation = validate_tables(DOCUMENT_TYPE_BILL, tables)

    assert validation.data["procedures"][0]["price"] == "abc"
    assert not validation.is_valid
    for field in ("procedures[0].price", "financials.total_charges", "patient.dob"):
        assert any(error.startswith(f"{field}:") for error in validation.errors)


def test_rows_added_in_the_editor_become_list_items():
    tables = entities_to_tables(
        DOCUMENT_TYPE_DISCHARGE_SUMMARY,
        {**_discharge_summary(), "procedures": None, "medications": None},
    )
    tables["procedimientos"] = pd.DataFrame({"desc": ["Appendectomy", None]})
    tables["medicamentos"] = pd.DataFrame({"medicamento": ["Ibuprofen 400 mg"]})

    validation = validate_tables(DOCUMENT_TYPE_DISCHARGE_SUMMARY, tables)

    assert validation.is_valid
    assert validation.data["procedures"] == [{"desc": "Appendectomy"}, {"desc": None}]
    assert validation.data["medications"] == ["Ibuprofen 400 mg"]


def test_empty_list_tables_keep_the_column_types_of_the_schema():
    tables = entities_to_tables(DOCUMENT_TYPE_BILL, {**_bill(), "procedures": None})

    procedures = tables["procedimientos"]

    assert pd.api.types.is_string_dtype(procedures["cpt"])
    assert pd.api.types.is_float_dtype(procedures["price"])


def test_number_column_with_a_value_that_is_not_a_number_becomes_text():
    bill = _bill()
    bill["procedures"][0]["price"] = "abc"

    tables = entities_to_tables(DOCUMENT_TYPE_BILL, bill)

    assert list(tables["procedimientos"]["price"])[:2] == ["abc", "80"]
    assert tables_to_entities(DOCUMENT_TYPE_BILL, tables) == bill
