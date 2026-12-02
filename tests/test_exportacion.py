"""Pruebas de los ficheros de exportación, sin red y sin escribir en disco."""

import csv
import io
import json

import pandas as pd
import pytest
from openpyxl import load_workbook

from procesamiento_documental.exportacion import (
    export_file_name,
    to_csv_bytes,
    to_excel_bytes,
    to_json_bytes,
)
from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)
from procesamiento_documental.tablas import entities_to_tables
from procesamiento_documental.validacion import validate_extraction

SOURCE_FILE = "med_doc_bill_100001_noisy.jpg"


def _bill():
    return {
        "hospital": {
            "name": "General Hospital",
            "address": "1 Main Street",
            "npi": "0012345678",
        },
        "patient": {"name": "José Núñez", "dob": None, "mrn": "MRN-1039485"},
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
        "hospital_course": "Uneventful recovery, discharged on day 3.",
        "procedures": None,
        "medications": ["Paracetamol 1 g / 8 h", "Amoxicillin 500 mg / 8 h"],
    }


EXAMPLES = [
    (DOCUMENT_TYPE_BILL, _bill()),
    (DOCUMENT_TYPE_DISCHARGE_SUMMARY, _discharge_summary()),
]


def _csv_rows(content: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig"), newline="")))


def _excel_sheets(content: bytes) -> dict[str, pd.DataFrame]:
    return pd.read_excel(io.BytesIO(content), sheet_name=None, dtype=str)


def test_file_name_uses_the_document_name_without_its_extension():
    assert export_file_name(SOURCE_FILE, "json") == (
        "med_doc_bill_100001_noisy_entidades.json"
    )
    assert export_file_name("alta.v2.JPEG", "xlsx") == "alta.v2_entidades.xlsx"


@pytest.mark.parametrize("validated_by_human", [True, False])
@pytest.mark.parametrize(("document_type", "entities"), EXAMPLES)
def test_json_has_the_review_mark_and_valid_entities(
    document_type, entities, validated_by_human
):
    content = to_json_bytes(SOURCE_FILE, document_type, entities, validated_by_human)

    export = json.loads(content)
    assert list(export) == [
        "source_file",
        "document_type",
        "validated_by_human",
        "entities",
    ]
    assert export["source_file"] == SOURCE_FILE
    assert export["document_type"] == document_type
    assert export["validated_by_human"] is validated_by_human
    assert export["entities"] == entities
    validation = validate_extraction(document_type, json.dumps(export["entities"]))
    assert validation.is_valid, validation.errors


def test_json_keeps_non_ascii_text_readable():
    content = to_json_bytes(SOURCE_FILE, DOCUMENT_TYPE_BILL, _bill(), False)

    assert "José Núñez" in content.decode("utf-8")


def test_csv_has_one_row_per_value_with_its_path():
    rows = _csv_rows(to_csv_bytes(_bill()))

    assert rows[0] == ["campo", "valor"]
    values = dict(rows[1:])
    assert len(values) == len(rows) - 1
    assert values["procedures[0].cpt"] == "0260"
    assert values["hospital.npi"] == "0012345678"
    assert values["patient.name"] == "José Núñez"
    assert values["procedures[0].price"] == "1200.5"
    assert values["procedures[1].price"] == "80"
    # Un `null` conserva su fila, con el valor vacío.
    assert values["patient.dob"] == ""
    assert values["procedures[2].cpt"] == ""


def test_csv_header_follows_the_byte_order_mark():
    assert to_csv_bytes(_bill()).startswith(b"\xef\xbb\xbfcampo,valor\r\n")


def test_csv_lists_of_text_and_null_lists():
    values = dict(_csv_rows(to_csv_bytes(_discharge_summary()))[1:])

    assert values["medications[1]"] == "Amoxicillin 500 mg / 8 h"
    assert values["procedures"] == ""
    assert values["hospital_course"] == "Uneventful recovery, discharged on day 3."


@pytest.mark.parametrize(("document_type", "entities"), EXAMPLES)
def test_excel_has_one_sheet_per_table_with_its_rows(document_type, entities):
    sheets = _excel_sheets(to_excel_bytes(document_type, entities))

    tables = entities_to_tables(document_type, entities)
    assert list(sheets) == list(tables)
    for name, table in tables.items():
        assert len(sheets[name]) == len(table)
        assert list(sheets[name].columns) == list(table.columns)


def test_excel_sheets_of_each_document_type():
    bill = _excel_sheets(to_excel_bytes(DOCUMENT_TYPE_BILL, _bill()))
    discharge_summary = _excel_sheets(
        to_excel_bytes(DOCUMENT_TYPE_DISCHARGE_SUMMARY, _discharge_summary())
    )

    assert list(bill) == ["campos", "procedimientos"]
    assert list(discharge_summary) == ["campos", "procedimientos", "medicamentos"]
    assert (
        list(discharge_summary["medicamentos"]["medicamento"])
        == (_discharge_summary()["medications"])
    )
    assert len(discharge_summary["procedimientos"]) == 0


def test_excel_keeps_leading_zeros_and_edited_values():
    sheets = _excel_sheets(to_excel_bytes(DOCUMENT_TYPE_BILL, _bill()))

    fields = sheets["campos"].set_index("campo")["valor"]
    assert sheets["procedimientos"]["cpt"][0] == "0260"
    assert fields["hospital.npi"] == "0012345678"
    assert fields["patient.mrn"] == "MRN-1039485"


def test_excel_does_not_turn_document_text_into_formulas():
    entities = {**_bill(), "diagnosis": "=1+1"}

    workbook = load_workbook(io.BytesIO(to_excel_bytes(DOCUMENT_TYPE_BILL, entities)))

    cells = {row[0].value: row[1] for row in workbook["campos"].iter_rows()}
    assert cells["diagnosis"].value == "=1+1"
    assert cells["diagnosis"].data_type == "s"


def test_json_incluye_los_campos_adicionales_aparte_de_entities():
    exported = json.loads(
        to_json_bytes(
            SOURCE_FILE, DOCUMENT_TYPE_BILL, _bill(), True, {"habitación": "12"}
        )
    )

    assert exported["additional_fields"] == {"habitación": "12"}
    assert "habitación" not in exported["entities"]


def test_json_sin_campos_adicionales_conserva_su_formato():
    exported = json.loads(to_json_bytes(SOURCE_FILE, DOCUMENT_TYPE_BILL, _bill(), True))

    assert "additional_fields" not in exported


def test_csv_pone_los_campos_adicionales_al_final_con_su_ruta():
    content = to_csv_bytes(_bill(), {"nombre del hospital": "Álvaro"})
    rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig"), newline="")))

    assert rows[-1] == ["additional_fields.nombre del hospital", "Álvaro"]
    assert ["patient.name", "José Núñez"] in rows


def test_excel_añade_la_hoja_de_campos_adicionales_solo_si_los_hay():
    with_fields = load_workbook(
        io.BytesIO(to_excel_bytes(DOCUMENT_TYPE_BILL, _bill(), {"sala": "=A1"}))
    )
    without = load_workbook(io.BytesIO(to_excel_bytes(DOCUMENT_TYPE_BILL, _bill())))

    sheet = with_fields["campos_adicionales"]
    assert [[cell.value for cell in row] for row in sheet.iter_rows()] == [
        ["campo", "valor"],
        ["sala", "=A1"],
    ]
    # Un texto que empieza por `=` es un dato, no una fórmula.
    assert sheet["B2"].data_type == "s"
    assert "campos_adicionales" not in without.sheetnames
