"""Prueba los prompts de clasificación y extracción contra Groq.

Desde la raíz del repositorio:
    .venv\\Scripts\\python.exe tests\\envio_imagenes_groq.py
"""

import base64
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from groq import Groq

from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
    DOCUMENT_TYPES,
    build_classification_request,
    build_extraction_request,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATHS = {
    DOCUMENT_TYPE_BILL: PROJECT_ROOT / "src" / "Hospital_Bill.json",
    DOCUMENT_TYPE_DISCHARGE_SUMMARY: PROJECT_ROOT / "src" / "Discharge_Summary.json",
}


def _find_sample_image() -> Path:
    """Devuelve el primer JPEG de data/raw en orden alfabético."""
    raw_data_dir = PROJECT_ROOT / "data" / "raw"
    images = sorted(
        path
        for path in raw_data_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg"}
    )
    if not images:
        raise FileNotFoundError(f"No se encontraron imágenes JPEG en {raw_data_dir}.")
    return images[0]


def _get_response_text(response: Any, step: str) -> str:
    """Obtiene el texto de la primera opción de respuesta de Groq."""
    if not response.choices or response.choices[0].message.content is None:
        raise RuntimeError(f"Groq no devolvió contenido para la {step}.")
    return response.choices[0].message.content


def _parse_classification(raw_response: str) -> str:
    """Valida y devuelve el tipo documental de la respuesta de clasificación."""
    try:
        result = json.loads(raw_response)
    except json.JSONDecodeError as error:
        raise ValueError("La clasificación no devolvió un JSON válido.") from error

    if (
        not isinstance(result, dict)
        or result.get("document_type") not in DOCUMENT_TYPES
    ):
        raise ValueError(
            "La clasificación debe devolver document_type con uno de estos valores: "
            f"{', '.join(DOCUMENT_TYPES)}."
        )
    return result["document_type"]


def main() -> None:
    """Clasifica y extrae una imagen con los prompts del proyecto."""
    load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")
    if not api_key:
        raise RuntimeError("Falta configurar la variable de entorno GROQ_API_KEY.")
    if not model:
        raise RuntimeError("Falta configurar la variable de entorno GROQ_MODEL.")

    image_path = _find_sample_image()
    image_data_url = "data:image/jpeg;base64," + base64.b64encode(
        image_path.read_bytes()
    ).decode("ascii")
    client = Groq(api_key=api_key)

    print(f"Imagen: {image_path.relative_to(PROJECT_ROOT)}")
    classification_messages, classification_format = build_classification_request(
        image_data_url
    )
    classification_response = client.chat.completions.create(
        model=model,
        messages=classification_messages,
        response_format=classification_format,
    )
    classification_text = _get_response_text(classification_response, "clasificación")
    document_type = _parse_classification(classification_text)
    print(f"\nClasificación ({document_type}):")
    print(json.dumps(json.loads(classification_text), ensure_ascii=False, indent=2))

    schema_path = SCHEMA_PATHS[document_type]
    with schema_path.open(encoding="utf-8") as schema_file:
        extraction_schema = json.load(schema_file)

    extraction_messages, extraction_format = build_extraction_request(
        document_type, image_data_url, extraction_schema
    )
    extraction_response = client.chat.completions.create(
        model=model,
        messages=extraction_messages,
        response_format=extraction_format,
    )
    extraction_text = _get_response_text(extraction_response, "extracción")

    print("\nExtracción:")
    try:
        extraction_result = json.loads(extraction_text)
    except json.JSONDecodeError:
        print("La respuesta de extracción no es JSON válido.")
        print(extraction_text)
    else:
        print(json.dumps(extraction_result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
