"""Reconocimiento local de texto y localización de evidencias en imágenes."""

import contextlib
import io
import re
import threading
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import TypedDict

import numpy as np
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError
from rapidocr_onnxruntime import RapidOCR


class OCRLine(TypedDict):
    """Una línea reconocida y su caja en coordenadas de píxel."""

    block_id: str
    page: int
    text: str
    box: tuple[int, int, int, int]
    confidence: float


BoundingBox = tuple[int, int, int, int]
MIN_OCR_CONFIDENCE = 0.5
_OCR_BOX_COLOR = (0, 112, 243)
_NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9])[-+]?\d[\d,]*(?:\.\d+)?")


class ErrorOCR(RuntimeError):
    """Error legible al leer texto o dibujar sus evidencias."""


# El motor se carga una sola vez aunque lo pidan a la vez la precarga y un documento.
_engine_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load_ocr_engine() -> RapidOCR:
    return RapidOCR()


def _ocr_engine() -> RapidOCR:
    with _engine_lock:
        return _load_ocr_engine()


def warm_up_ocr() -> None:
    """Carga el motor OCR para que el primer documento no espere a que se cargue.

    Si falla, no lanza: el error se muestra cuando se procese un documento.
    """
    with contextlib.suppress(ImportError, OSError, RuntimeError, ValueError):
        _ocr_engine()


def recognize_image(image_bytes: bytes, *, page_number: int = 1) -> list[OCRLine]:
    """Reconoce líneas en una imagen y conserva sus cajas originales."""
    if page_number < 1:
        raise ValueError("page_number debe ser al menos 1.")
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise ErrorOCR("No se pudo leer la imagen para el OCR.") from error

    bgr_image = np.asarray(image)[:, :, ::-1].copy()
    try:
        output = _ocr_engine()(bgr_image)
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        raise ErrorOCR(f"No se pudo ejecutar el OCR: {error}") from error

    if not isinstance(output, tuple) or not output:
        raise ErrorOCR("El motor OCR devolvió una respuesta inesperada.")
    raw_lines = output[0]
    if raw_lines is None:
        return []
    if not isinstance(raw_lines, list):
        raise ErrorOCR("El motor OCR devolvió una respuesta inesperada.")

    lines = []
    for line_index, raw_line in enumerate(raw_lines, start=1):
        try:
            points, text, confidence = raw_line
            coordinates = np.asarray(points, dtype=float)
            score = float(confidence)
        except (TypeError, ValueError) as error:
            raise ErrorOCR("El motor OCR devolvió una línea no válida.") from error
        if (
            not isinstance(text, str)
            or coordinates.shape != (4, 2)
            or not np.isfinite(coordinates).all()
            or not 0 <= score <= 1
        ):
            raise ErrorOCR("El motor OCR devolvió una línea no válida.")
        if score < MIN_OCR_CONFIDENCE or not text.strip():
            continue
        left, top = np.floor(coordinates.min(axis=0)).astype(int)
        right, bottom = np.ceil(coordinates.max(axis=0)).astype(int)
        if right <= left or bottom <= top:
            continue
        lines.append(
            {
                "block_id": f"p{page_number}-b{line_index}",
                "page": page_number,
                "text": text.strip(),
                "box": (int(left), int(top), int(right), int(bottom)),
                "confidence": score,
            }
        )
    return lines


def recognize_pages(pages: list[bytes]) -> list[OCRLine]:
    """Reconoce varias páginas y conserva IDs estables para sus bloques OCR."""
    if not pages:
        raise ValueError("El documento debe contener al menos una página.")
    return [
        line
        for page_number, image_bytes in enumerate(pages, start=1)
        for line in recognize_image(image_bytes, page_number=page_number)
    ]


def locate_evidence(
    evidence: list[dict[str, object]], lines: list[OCRLine]
) -> tuple[list[BoundingBox], list[str]]:
    """Asocia las evidencias del chat con las cajas que contienen sus valores."""
    boxes = set()
    unresolved = []
    for item in evidence:
        field = item.get("field")
        if not isinstance(field, str):
            continue
        block_ids = item.get("block_ids")
        if isinstance(block_ids, list):
            matched = {line["box"] for line in lines if line["block_id"] in block_ids}
            if matched:
                boxes.update(matched)
            else:
                unresolved.append(field)
            continue
        values = _evidence_values(item)
        matched = set()
        for value in values:
            matched.update(_find_value_boxes(value, lines))
        if matched:
            boxes.update(matched)
        else:
            unresolved.append(field)
    return sorted(boxes), list(dict.fromkeys(unresolved))


def draw_evidence_boxes(image_bytes: bytes, boxes: list[BoundingBox]) -> bytes:
    """Devuelve una copia PNG de la imagen con cajas alrededor de las evidencias."""
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise ErrorOCR(
            "No se pudo leer la imagen para dibujar las evidencias."
        ) from error

    draw = ImageDraw.Draw(image)
    width = max(2, min(image.size) // 400)
    for left, top, right, bottom in boxes:
        draw.rectangle(
            (
                max(0, left),
                max(0, top),
                min(image.width - 1, right),
                min(image.height - 1, bottom),
            ),
            outline=(255, 75, 75),
            width=width,
        )

    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def draw_numbered_boxes(
    image_bytes: bytes, boxes: list[tuple[int, BoundingBox]]
) -> bytes:
    """Devuelve una copia PNG con todas las cajas del OCR, cada una con su número.

    El número es el de la fila de la tabla de líneas, para poder casar una caja con
    su texto y sus coordenadas. Las cajas van en azul, para no confundirlas con las
    rojas de `draw_evidence_boxes()`.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise ErrorOCR("No se pudo leer la imagen para dibujar el OCR.") from error

    draw = ImageDraw.Draw(image)
    width = max(2, min(image.size) // 400)
    font = ImageFont.load_default(size=max(12, min(image.size) // 50))
    padding = max(2, width)
    for number, (left, top, right, bottom) in boxes:
        left, top = max(0, left), max(0, top)
        draw.rectangle(
            (left, top, min(image.width - 1, right), min(image.height - 1, bottom)),
            outline=_OCR_BOX_COLOR,
            width=width,
        )
        label = str(number)
        text_left, text_top, text_right, text_bottom = draw.textbbox(
            (0, 0), label, font=font
        )
        label_width = text_right - text_left + 2 * padding
        label_height = text_bottom - text_top + 2 * padding
        # La etiqueta va justo encima de la caja y, si no cabe, dentro de ella.
        label_top = top - label_height if top >= label_height else top
        draw.rectangle(
            (left, label_top, left + label_width, label_top + label_height),
            fill=_OCR_BOX_COLOR,
        )
        draw.text(
            (left + padding - text_left, label_top + padding - text_top),
            label,
            fill=(255, 255, 255),
            font=font,
        )

    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _evidence_values(item: dict[str, object]) -> list[str | int | float]:
    changes = item.get("changes", [])
    values = []
    if isinstance(changes, list):
        for change in changes:
            if isinstance(change, dict):
                values.extend(_scalar_values(change.get("original")))
    values.extend(_scalar_values(item.get("value")))
    unique = []
    seen = set()
    for value in values:
        key = (type(value).__name__, str(value))
        if key not in seen:
            seen.add(key)
            unique.append(value)
    return unique


def _scalar_values(value: object) -> list[str | int | float]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [value]
    if isinstance(value, dict):
        return [
            scalar for nested in value.values() for scalar in _scalar_values(nested)
        ]
    if isinstance(value, list):
        return [scalar for nested in value for scalar in _scalar_values(nested)]
    return []


def _find_value_boxes(
    value: str | int | float, lines: list[OCRLine]
) -> set[BoundingBox]:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _find_number_boxes(value, lines)
    variants = _text_variants(value)
    boxes = set()
    for variant in variants:
        boxes.update(_find_text_boxes(variant, lines))
    return boxes


def _find_number_boxes(value: int | float, lines: list[OCRLine]) -> set[BoundingBox]:
    expected = Decimal(str(value))
    boxes = set()
    for line in lines:
        for match in _NUMBER_PATTERN.finditer(line["text"]):
            try:
                candidate = Decimal(match.group().replace(",", ""))
            except InvalidOperation:
                continue
            if candidate == expected:
                boxes.add(line["box"])
                break
    return boxes


def _text_variants(value: str) -> set[str]:
    variants = {_normalize(value)}
    try:
        parsed_date = date.fromisoformat(value)
    except ValueError:
        return {variant for variant in variants if variant}
    variants.update(
        {
            _normalize(parsed_date.strftime("%m/%d/%Y")),
            _normalize(parsed_date.strftime("%m/%d/%y")),
        }
    )
    return {variant for variant in variants if variant}


def _find_text_boxes(value: str, lines: list[OCRLine]) -> set[BoundingBox]:
    normalized_tokens = []
    line_indices = []
    token_boundaries = {0}
    for index, line in enumerate(lines):
        for token in re.findall(r"[^\W_]+", line["text"], flags=re.UNICODE):
            normalized = _normalize(token)
            if normalized:
                normalized_tokens.append(normalized)
                line_indices.extend([index] * len(normalized))
                token_boundaries.add(len(line_indices) - len(normalized))
                token_boundaries.add(len(line_indices))
    joined = "".join(normalized_tokens)
    boxes = set()
    start = 0
    while True:
        match_start = joined.find(value, start)
        if match_start < 0:
            break
        match_end = match_start + len(value)
        indices = set(line_indices[match_start:match_end])
        if (
            match_start in token_boundaries
            and match_end in token_boundaries
            and (len(value) >= 12 or len(indices) == 1)
        ):
            boxes.update(lines[index]["box"] for index in indices)
        start = match_start + 1
    return boxes


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value).casefold()
    return "".join(character for character in decomposed if character.isalnum())
