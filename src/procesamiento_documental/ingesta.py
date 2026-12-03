"""Ingesta del dataset: imágenes de `data/raw/` y verdad de `data/processed/`."""

import base64
import csv
import io
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
    DOCUMENT_TYPES,
)

# Válidos con el paquete instalado en modo editable (`pip install -e .`).
_DATA_DIR: Final = Path(__file__).resolve().parents[2] / "data"
DEFAULT_IMAGE_DIR: Final = _DATA_DIR / "raw"
# Verdad de referencia sin los campos que no aparecen en las imágenes de cada tipo
# (`Notebooks/limpieza_datos.ipynb`).
DEFAULT_GROUND_TRUTH_DIR: Final = _DATA_DIR / "processed"

# Carpeta de imágenes y CSV de verdad de referencia de cada tipo documental.
DATASET_LAYOUT: Final = {
    DOCUMENT_TYPE_BILL: ("bills", "medical_bills_cleaned.csv"),
    DOCUMENT_TYPE_DISCHARGE_SUMMARY: (
        "discharge_summaries",
        "discharge_summaries_cleaned.csv",
    ),
}

JPEG_SIGNATURE: Final = b"\xff\xd8\xff"
PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
PDF_SIGNATURE: Final = b"%PDF-"
MAX_DOCUMENT_PAGES: Final = 100


@dataclass(frozen=True)
class Document:
    """Una imagen del dataset con su tipo real y su verdad de referencia."""

    image_path: Path
    document_type: str
    ground_truth: dict

    @property
    def filename(self) -> str:
        return self.image_path.name


def load_dataset(
    image_dir: Path = DEFAULT_IMAGE_DIR,
    ground_truth_dir: Path = DEFAULT_GROUND_TRUTH_DIR,
) -> list[Document]:
    """Lee los CSV de verdad de referencia y enlaza cada fila con su imagen.

    `image_dir` contiene una carpeta de imágenes por tipo y `ground_truth_dir`, un
    CSV por tipo.

    Devuelve primero las facturas y después los informes de alta, en el orden de
    los CSV. Falla si a una fila le falta la imagen, si su tipo no es el de su CSV
    o si su JSON no es un objeto.
    """
    documents = []
    for document_type, (image_folder, csv_name) in DATASET_LAYOUT.items():
        documents.extend(
            _load_ground_truth(
                ground_truth_dir / csv_name, image_dir / image_folder, document_type
            )
        )
    return documents


def _load_ground_truth(
    csv_path: Path, image_dir: Path, document_type: str
) -> list[Document]:
    """Lee un CSV de verdad de referencia (`filename`, `document_type`, `json_data`)."""
    documents = []
    with csv_path.open(encoding="utf-8", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            filename = row["filename"]
            if row["document_type"] != document_type:
                raise ValueError(
                    f"{csv_path.name}: {filename} tiene tipo "
                    f"{row['document_type']!r}; se esperaba {document_type!r}."
                )
            image_path = image_dir / filename
            if not image_path.is_file():
                raise FileNotFoundError(f"Falta la imagen {image_path}.")
            ground_truth = json.loads(row["json_data"])
            if not isinstance(ground_truth, dict):
                raise ValueError(
                    f"{csv_path.name}: la verdad de {filename} no es un objeto JSON."
                )
            documents.append(Document(image_path, document_type, ground_truth))
    return documents


def sample_documents(
    documents: list[Document], per_type: int, *, seed: int
) -> list[Document]:
    """Elige al azar `per_type` documentos de cada tipo, de forma reproducible."""
    rng = random.Random(seed)
    sample = []
    for document_type in DOCUMENT_TYPES:
        candidates = [doc for doc in documents if doc.document_type == document_type]
        sample.extend(rng.sample(candidates, per_type))
    return sample


def batch_number(member: int, day: int, members: int = 3) -> int:
    """Lote que corresponde a un integrante (desde 1) en un día (desde 1).

    El día 1 reparte los lotes 1 a `members`, el día 2 los siguientes, y así: dos
    combinaciones distintas nunca dan el mismo lote.
    """
    if not 1 <= member <= members:
        raise ValueError(f"El integrante debe estar entre 1 y {members}.")
    if day < 1:
        raise ValueError("El día debe ser 1 o mayor.")
    return (day - 1) * members + member


def batch_documents(
    documents: list[Document],
    batch: int,
    per_type: int,
    *,
    seed: int,
    take: int | None = None,
) -> list[Document]:
    """Lote `batch` (desde 1): `per_type` documentos de cada tipo, sin repetir.

    Cada tipo se baraja una vez con `seed`, y el lote `k` toma el tramo `k` de
    `per_type` documentos, así que dos lotes nunca comparten documentos. Con `take`
    se usan solo los `take` primeros de cada tipo del lote, para pruebas cortas.
    Lanza `ValueError` si el lote no cabe en el dataset.
    """
    if batch < 1:
        raise ValueError("El lote debe ser 1 o mayor.")
    take = per_type if take is None else take
    if not 1 <= take <= per_type:
        raise ValueError(f"Solo se pueden usar entre 1 y {per_type} por tipo.")
    rng = random.Random(seed)
    start = (batch - 1) * per_type
    sample = []
    for document_type in DOCUMENT_TYPES:
        candidates = [doc for doc in documents if doc.document_type == document_type]
        if start + per_type > len(candidates):
            raise ValueError(
                f"El lote {batch} no cabe: solo hay {len(candidates)} documentos "
                f"de tipo {document_type}."
            )
        rng.shuffle(candidates)
        sample.extend(candidates[start : start + take])
    return sample


def is_jpeg(image: bytes) -> bool:
    """Dice si el contenido es un JPEG, por su firma y no por la extensión."""
    return image.startswith(JPEG_SIGNATURE)


def is_supported_document(content: bytes) -> bool:
    """Dice si el contenido es una imagen admitida o un documento PDF."""
    return content.startswith((JPEG_SIGNATURE, PNG_SIGNATURE, PDF_SIGNATURE))


def render_document_pages(content: bytes) -> list[bytes]:
    """Valida un documento y devuelve sus páginas como imágenes PNG/JPEG."""
    if content.startswith(PDF_SIGNATURE):
        return _render_pdf_pages(content)
    if not is_supported_document(content):
        raise ValueError("El documento debe ser una imagen JPEG/PNG o un PDF.")
    try:
        with Image.open(io.BytesIO(content)) as image:
            image.verify()
    except (ImportError, OSError, UnidentifiedImageError) as error:
        raise ValueError("No se pudo leer la imagen del documento.") from error
    return [content]


def _render_pdf_pages(content: bytes) -> list[bytes]:
    try:
        document = pdfium.PdfDocument(content)
    except (pdfium.PdfiumError, OSError) as error:
        raise ValueError(f"No se pudo leer el PDF: {error}") from error
    if len(document) == 0:
        raise ValueError("El PDF no contiene páginas.")
    if len(document) > MAX_DOCUMENT_PAGES:
        raise ValueError(f"El PDF supera el límite de {MAX_DOCUMENT_PAGES} páginas.")

    pages = []
    try:
        for page in document:
            image = page.render(scale=2).to_pil()
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            pages.append(buffer.getvalue())
    except (pdfium.PdfiumError, OSError, ValueError) as error:
        raise ValueError(f"No se pudo renderizar el PDF: {error}") from error
    finally:
        document.close()
    return pages


def image_to_data_url(image: bytes) -> str:
    """Codifica una imagen JPEG o PNG como data URL para enviarla a Groq."""
    if image.startswith(JPEG_SIGNATURE):
        mime_type = "image/jpeg"
    elif image.startswith(PNG_SIGNATURE):
        mime_type = "image/png"
    else:
        raise ValueError("La imagen debe ser un JPEG o PNG válido.")
    return f"data:{mime_type};base64," + base64.b64encode(image).decode("ascii")
