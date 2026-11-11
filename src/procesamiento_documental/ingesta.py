"""Ingesta del dataset: imágenes de `data/raw/` y verdad de `data/processed/`."""

import base64
import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
    DOCUMENT_TYPES,
)

<<<<<<< HEAD
# Válido con el paquete instalado en modo editable (`pip install -e .`).
DEFAULT_DATA_DIR: Final = Path(__file__).resolve().parents[2] / "data" / "raw"
PROCESSED_DATA_DIR: Final = Path(__file__).resolve().parents[2] / "data" / "processed"
=======
# Válidos con el paquete instalado en modo editable (`pip install -e .`).
_DATA_DIR: Final = Path(__file__).resolve().parents[2] / "data"
DEFAULT_IMAGE_DIR: Final = _DATA_DIR / "raw"
# Verdad de referencia sin los campos que no aparecen en las imágenes de cada tipo
# (`Notebooks/limpieza_datos.ipynb`).
DEFAULT_GROUND_TRUTH_DIR: Final = _DATA_DIR / "processed"
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76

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


def load_evaluation_dataset(
    image_dir: Path = DEFAULT_DATA_DIR,
    reference_dir: Path = PROCESSED_DATA_DIR,
) -> list[Document]:
    """Carga las imágenes originales y sus referencias depuradas."""
    filenames = {
        DOCUMENT_TYPE_BILL: "medical_bills_cleaned.csv",
        DOCUMENT_TYPE_DISCHARGE_SUMMARY: "discharge_summaries_cleaned.csv",
    }
    documents = []
    for document_type, (image_folder, _) in DATASET_LAYOUT.items():
        documents.extend(
            _load_ground_truth(
                reference_dir / filenames[document_type],
                image_dir / image_folder,
                document_type,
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


def image_to_data_url(image: bytes) -> str:
    """Codifica una imagen JPEG o PNG como data URL para enviarla a Groq."""
    if image.startswith(JPEG_SIGNATURE):
        mime_type = "image/jpeg"
    elif image.startswith(PNG_SIGNATURE):
        mime_type = "image/png"
    else:
        raise ValueError("La imagen debe ser un JPEG o PNG válido.")
    return f"data:{mime_type};base64," + base64.b64encode(image).decode("ascii")
