"""Pruebas de la ingesta con un dataset mínimo creado en un directorio temporal."""

import base64
import csv
import io
import json
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image

from procesamiento_documental.ingesta import (
    DATASET_LAYOUT,
    Document,
    batch_documents,
    batch_number,
    image_to_data_url,
    is_jpeg,
    is_supported_document,
    load_dataset,
    render_document_pages,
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


def test_load_dataset_reads_images_and_references_from_their_own_dirs(tmp_path):
    images = tmp_path / "raw"
    cleaned = tmp_path / "processed"
    cleaned.mkdir()
    _write_dataset(images, per_type=1)
    for _, csv_name in DATASET_LAYOUT.values():
        rows = (images / csv_name).read_text(encoding="utf-8")
        (images / csv_name).unlink()
        (cleaned / csv_name).write_text(
            rows.replace('"{""id"": 0}"', '"{""cleaned"": true}"'), encoding="utf-8"
        )

    documents = load_dataset(images, cleaned)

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


def test_is_jpeg_checks_the_content():
    assert is_jpeg(JPEG_BYTES)
    assert not is_jpeg(PNG_BYTES)
    assert not is_jpeg(b"")


def test_render_document_pages_accepts_a_valid_png():
    image = Image.new("RGB", (10, 10), color="white")
    output = io.BytesIO()
    image.save(output, format="PNG")

    pages = render_document_pages(output.getvalue())

    assert len(pages) == 1
    assert pages[0] == output.getvalue()
    assert is_supported_document(output.getvalue())


def test_render_document_pages_renders_all_pdf_pages():
    first = Image.new("RGB", (20, 20), color="white")
    second = Image.new("RGB", (20, 20), color="black")
    output = io.BytesIO()
    first.save(output, format="PDF", save_all=True, append_images=[second])

    pages = render_document_pages(output.getvalue())

    assert len(pages) == 2
    assert all(page.startswith(PNG_BYTES[:8]) for page in pages)


def test_render_document_pages_rejects_invalid_pdf():
    with pytest.raises(ValueError, match="No se pudo leer el PDF"):
        render_document_pages(b"%PDF-invalid")


def _documents(per_type):
    return [
        Document(Path(f"{document_type}_{index}.jpg"), document_type, {})
        for document_type in DOCUMENT_TYPES
        for index in range(per_type)
    ]


def test_cada_integrante_y_dia_tiene_su_propio_lote():
    numbers = [
        batch_number(member, day) for day in (1, 2, 3, 4) for member in (1, 2, 3)
    ]

    assert numbers == list(range(1, 13))


@pytest.mark.parametrize(("member", "day"), [(0, 1), (4, 1), (1, 0)])
def test_integrante_o_dia_fuera_de_rango(member, day):
    with pytest.raises(ValueError):
        batch_number(member, day)


def test_los_lotes_son_disjuntos_y_reproducibles():
    documents = _documents(60)

    batches = [batch_documents(documents, k, 5, seed=42) for k in range(1, 13)]

    names = [doc.filename for batch in batches for doc in batch]
    assert len(names) == len(set(names)) == 12 * 10
    for batch in batches:
        assert Counter(doc.document_type for doc in batch) == dict.fromkeys(
            DOCUMENT_TYPES, 5
        )
    assert batch_documents(documents, 3, 5, seed=42) == batches[2]


def test_take_usa_los_primeros_del_lote():
    documents = _documents(20)

    full = batch_documents(documents, 2, 5, seed=42)
    short = batch_documents(documents, 2, 5, seed=42, take=2)

    assert short == full[:2] + full[5:7]


def test_un_lote_que_no_cabe_da_error():
    with pytest.raises(ValueError, match="lote 3"):
        batch_documents(_documents(10), 3, 5, seed=42)
