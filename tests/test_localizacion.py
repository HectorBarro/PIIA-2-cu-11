"""Pruebas del OCR y de la asociación de evidencias con la imagen."""

import io

import pytest
from PIL import Image

from procesamiento_documental.localizacion import (
    ErrorOCR,
    draw_evidence_boxes,
    draw_numbered_boxes,
    locate_evidence,
    recognize_image,
    recognize_pages,
    warm_up_ocr,
)


def _pixels(image):
    """Los píxeles RGB de una imagen, sin depender de la versión de Pillow."""
    data = image.convert("RGB").tobytes()
    return list(zip(data[0::3], data[1::3], data[2::3], strict=True))


def _line(text, box, confidence=0.95, *, block_id="p1-b1", page=1):
    return {
        "block_id": block_id,
        "page": page,
        "text": text,
        "box": box,
        "confidence": confidence,
    }


def test_recognize_image_keeps_only_valid_confident_lines(monkeypatch):
    image = Image.new("RGB", (10, 10), color="white")
    image_bytes = io.BytesIO()
    image.save(image_bytes, format="PNG")

    class Engine:
        def __call__(self, pixels):
            assert pixels.shape == (10, 10, 3)
            assert pixels[0, 0].tolist() == [255, 255, 255]
            return (
                [
                    ([[1, 2], [6, 2], [6, 5], [1, 5]], "MRN 1039485", 0.9),
                    ([[1, 6], [6, 6], [6, 8], [1, 8]], "unclear", 0.2),
                ],
                0.01,
            )

    monkeypatch.setattr(
        "procesamiento_documental.localizacion._ocr_engine", lambda: Engine()
    )

    lines = recognize_image(image_bytes.getvalue())

    assert lines == [
        {
            "block_id": "p1-b1",
            "page": 1,
            "text": "MRN 1039485",
            "box": (1, 2, 6, 5),
            "confidence": 0.9,
        }
    ]


def test_warm_up_ocr_loads_the_engine_and_hides_its_errors(monkeypatch):
    loads = []
    monkeypatch.setattr(
        "procesamiento_documental.localizacion._ocr_engine",
        lambda: loads.append(1),
    )
    warm_up_ocr()
    assert loads == [1]

    def broken():
        raise OSError("modelo ONNX no encontrado")

    monkeypatch.setattr("procesamiento_documental.localizacion._ocr_engine", broken)
    warm_up_ocr()


def test_recognize_image_reports_invalid_image():
    with pytest.raises(ErrorOCR, match="No se pudo leer la imagen"):
        recognize_image(b"not an image")


def test_locate_evidence_matches_corrected_values_and_parent_objects():
    lines = [
        _line("Patient MRN: 1039485", (10, 20, 120, 40)),
        _line("Date of birth: 01/05/2021", (10, 45, 150, 65)),
        _line("Total charges: $1,234.50", (10, 70, 180, 90)),
    ]
    evidence = [
        {
            "source": "entities",
            "field": "patient.mrn",
            "value": "MRN-1039485",
            "changes": [
                {
                    "field": "patient.mrn",
                    "original": "1039485",
                    "validated": "MRN-1039485",
                }
            ],
        },
        {
            "source": "entities",
            "field": "patient",
            "value": {"dob": "2021-01-05"},
        },
        {
            "source": "entities",
            "field": "financials.total_charges",
            "value": 1234.5,
        },
    ]

    boxes, unresolved = locate_evidence(evidence, lines)

    assert boxes == [
        (10, 20, 120, 40),
        (10, 45, 150, 65),
        (10, 70, 180, 90),
    ]
    assert unresolved == []


def test_locate_evidence_accepts_a_match_on_either_side_of_a_correction():
    lines = [_line("MRN-1", (10, 20, 50, 40))]
    evidence = [
        {
            "source": "entities",
            "field": "patient.mrn",
            "value": "MRN-1",
            "changes": [
                {"field": "patient.mrn", "original": "unreadable", "validated": "MRN-1"}
            ],
        }
    ]

    boxes, unresolved = locate_evidence(evidence, lines)

    assert boxes == [(10, 20, 50, 40)]
    assert unresolved == []


def test_locate_evidence_matches_text_across_lines_and_reports_missing_fields():
    lines = [
        _line("Patient is stable at", (10, 20, 120, 40)),
        _line("discharge home", (10, 45, 110, 65)),
    ]
    evidence = [
        {
            "source": "entities",
            "field": "hospital_course",
            "value": "Patient is stable at discharge home",
        },
        {"source": "entities", "field": "patient.mrn", "value": "999999"},
    ]

    boxes, unresolved = locate_evidence(evidence, lines)

    assert boxes == [(10, 20, 120, 40), (10, 45, 110, 65)]
    assert unresolved == ["patient.mrn"]


def test_locate_evidence_does_not_match_a_partial_word():
    lines = [_line("Annual report", (10, 20, 100, 40))]
    evidence = [{"source": "entities", "field": "heading", "value": "Ann"}]

    boxes, unresolved = locate_evidence(evidence, lines)

    assert boxes == []
    assert unresolved == ["heading"]


def test_locate_evidence_prefers_confirmed_ocr_block_ids():
    lines = [
        _line("same value", (1, 2, 20, 10)),
        _line("same value", (30, 2, 50, 10), block_id="p2-b1", page=2),
    ]

    boxes, unresolved = locate_evidence(
        [{"field": "name", "value": "same value", "block_ids": ["p2-b1"]}],
        lines,
    )

    assert boxes == [(30, 2, 50, 10)]
    assert unresolved == []


def test_locate_evidence_does_not_guess_when_profile_has_no_block_reference():
    lines = [_line("same value", (1, 2, 20, 10))]

    boxes, unresolved = locate_evidence(
        [{"field": "name", "value": "same value", "block_ids": []}], lines
    )

    assert boxes == []
    assert unresolved == ["name"]


def test_draw_evidence_boxes_returns_png_with_highlighted_border():
    image = Image.new("RGB", (20, 20), color="white")
    source = io.BytesIO()
    image.save(source, format="JPEG")

    annotated = Image.open(
        io.BytesIO(draw_evidence_boxes(source.getvalue(), [(2, 2, 10, 10)]))
    )

    assert annotated.format == "PNG"
    assert annotated.getpixel((2, 2)) == (255, 75, 75)


def test_recognize_pages_assigns_page_scoped_block_ids(monkeypatch):
    calls = []

    def recognize(_image, *, page_number):
        calls.append(page_number)
        return [
            {
                "block_id": f"p{page_number}-b1",
                "page": page_number,
                "text": "Value",
                "box": (1, 2, 3, 4),
                "confidence": 0.9,
            }
        ]

    monkeypatch.setattr(
        "procesamiento_documental.localizacion.recognize_image", recognize
    )

    lines = recognize_pages([b"page1", b"page2"])

    assert calls == [1, 2]
    assert [line["block_id"] for line in lines] == ["p1-b1", "p2-b1"]


def test_draw_numbered_boxes_marks_every_box_and_its_number():
    image = Image.new("RGB", (200, 200), color="white")
    source = io.BytesIO()
    image.save(source, format="PNG")

    annotated = Image.open(
        io.BytesIO(
            draw_numbered_boxes(
                source.getvalue(), [(1, (20, 60, 90, 90)), (2, (100, 120, 180, 150))]
            )
        )
    )

    blue = (0, 112, 243)
    assert annotated.format == "PNG"
    assert annotated.size == (200, 200)
    # El borde de cada caja es azul, distinto del rojo de las evidencias.
    assert annotated.getpixel((20, 75)) == blue
    assert annotated.getpixel((100, 135)) == blue
    # Cada caja lleva su número en una etiqueta justo encima.
    label = _pixels(annotated.crop((20, 40, 40, 60)))
    assert blue in label
    assert (255, 255, 255) in label
    # Lo que no es caja ni etiqueta no cambia.
    assert annotated.getpixel((150, 20)) == (255, 255, 255)


def test_draw_numbered_boxes_puts_the_label_inside_a_box_at_the_top_edge():
    source = io.BytesIO()
    Image.new("RGB", (100, 100), color="white").save(source, format="PNG")

    annotated = Image.open(
        io.BytesIO(draw_numbered_boxes(source.getvalue(), [(7, (10, 0, 60, 40))]))
    )

    # No cabe encima de la caja, así que la etiqueta queda dentro, más allá del
    # borde de 2 píxeles: hay fondo azul y el número en blanco.
    inside = _pixels(annotated.crop((13, 3, 25, 12)))
    assert (0, 112, 243) in inside
    assert (255, 255, 255) in inside


def test_draw_numbered_boxes_without_boxes_returns_the_same_picture():
    source = io.BytesIO()
    Image.new("RGB", (30, 30), color="white").save(source, format="PNG")

    annotated = Image.open(io.BytesIO(draw_numbered_boxes(source.getvalue(), [])))

    assert set(_pixels(annotated)) == {(255, 255, 255)}


def test_draw_numbered_boxes_rejects_content_that_is_not_an_image():
    with pytest.raises(ErrorOCR):
        draw_numbered_boxes(b"no es una imagen", [(1, (1, 1, 5, 5))])
