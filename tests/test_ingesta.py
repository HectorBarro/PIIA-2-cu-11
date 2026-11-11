"""Pruebas de la ingesta con un dataset mínimo creado en un directorio temporal."""

import base64
import csv
import json

import pytest

from procesamiento_documental.ingesta import (
    DATASET_LAYOUT,
    image_to_data_url,
    load_dataset,
    load_evaluation_dataset,
    sample_documents,
)
from procesamiento_documental.prompts import DOCUMENT_TYPE_BILL, DOCUMENT_TYPES

JPEG_BYTES = b"\xff\xd8\xff\xe0fake-jpeg"
PNG_BYTES = b"\x89PNG\r\n\x1a\nfake-png"


def _write_dataset(data_dir, per_type=3, rows_override=None):
    """Crea en un mismo directorio las carpetas de imágenes y los CSV de referencia."""
    for document_type, (image_dir, csv_name) in DATASET_LAYOUT.items():
        (data_dir / image_dir).mkdir(parents=True)
        rows = []
        for index in range(per_type):
            filename = f"{document_type}_{index}.jpg"
            (data_dir / image_dir / filename).write_bytes(JPEG_BYTES)
            rows.append([filename, document_type, json.dumps({"id": index})])
        if rows_override and document_type in rows_override:
            rows = rows_override[document_type]
        with (data_dir / csv_name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["filename", "document_type", "json_data"])
            writer.writerows(rows)


def test_load_dataset_links_rows_with_images(tmp_path):
    _write_dataset(tmp_path)

    documents = load_dataset(tmp_path, tmp_path)

    assert [doc.document_type for doc in documents] == [
        doc_type for doc_type in DOCUMENT_TYPES for _ in range(3)
    ]
    first = documents[0]
    assert first.filename == f"{DOCUMENT_TYPE_BILL}_0.jpg"
    assert first.image_path.read_bytes() == JPEG_BYTES
    assert first.ground_truth == {"id": 0}


def test_load_dataset_reads_multiline_json(tmp_path):
    rows = [["bill_0.jpg", "bill", json.dumps({"a": {"b": 1}}, indent=2)]]
    _write_dataset(tmp_path, per_type=1, rows_override={DOCUMENT_TYPE_BILL: rows})

    assert load_dataset(tmp_path, tmp_path)[0].ground_truth == {"a": {"b": 1}}


def test_load_dataset_rejects_missing_image(tmp_path):
    rows = [["missing.jpg", "bill", "{}"]]
    _write_dataset(tmp_path, rows_override={DOCUMENT_TYPE_BILL: rows})

    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path, tmp_path)


def test_evaluation_uses_cleaned_references(tmp_path):
    images = tmp_path / "raw"
    cleaned = tmp_path / "processed"
    cleaned.mkdir()
    _write_dataset(images, per_type=1)
    for document_type in DATASET_LAYOUT:
        name = (
            "medical_bills_cleaned.csv"
            if document_type == DOCUMENT_TYPE_BILL
            else "discharge_summaries_cleaned.csv"
        )
        with (cleaned / name).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["filename", "document_type", "json_data"])
            writer.writerow(
                [f"{document_type}_0.jpg", document_type, '{"cleaned": true}']
            )
    documents = load_evaluation_dataset(images, cleaned)
    assert len(documents) == 2
    assert all(document.ground_truth == {"cleaned": True} for document in documents)


@pytest.mark.parametrize(
    "row",
    [
        ["bill_0.jpg", "discharge_summary", "{}"],
        ["bill_0.jpg", "bill", "[]"],
    ],
)
def test_load_dataset_rejects_inconsistent_rows(tmp_path, row):
    _write_dataset(tmp_path, rows_override={DOCUMENT_TYPE_BILL: [row]})

    with pytest.raises(ValueError):
        load_dataset(tmp_path, tmp_path)


def test_sample_documents_is_balanced_and_reproducible(tmp_path):
    _write_dataset(tmp_path, per_type=10)
    documents = load_dataset(tmp_path, tmp_path)

    sample = sample_documents(documents, 4, seed=42)

    assert [doc.document_type for doc in sample].count(DOCUMENT_TYPE_BILL) == 4
    assert len(sample) == 8
    assert len({doc.filename for doc in sample}) == 8
    assert sample == sample_documents(documents, 4, seed=42)


def test_sample_documents_rejects_sample_larger_than_dataset(tmp_path):
    _write_dataset(tmp_path, per_type=2)

    with pytest.raises(ValueError):
        sample_documents(load_dataset(tmp_path, tmp_path), 3, seed=42)


def test_image_to_data_url_encodes_jpeg():
    data_url = image_to_data_url(JPEG_BYTES)

    prefix, encoded = data_url.split(",", 1)
    assert prefix == "data:image/jpeg;base64"
    assert base64.b64decode(encoded) == JPEG_BYTES


def test_image_to_data_url_encodes_png():
    data_url = image_to_data_url(PNG_BYTES)

    prefix, encoded = data_url.split(",", 1)
    assert prefix == "data:image/png;base64"
    assert base64.b64decode(encoded) == PNG_BYTES


def test_image_to_data_url_rejects_unsupported_format():
    with pytest.raises(ValueError, match="JPEG o PNG"):
        image_to_data_url(b"not an image")
