"""Prueba los prompts de clasificación y extracción contra Groq.

Desde la raíz del repositorio:
    .venv\\Scripts\\python.exe tests\\envio_imagenes_groq.py
"""

import json
from pathlib import Path

from dotenv import load_dotenv

from procesamiento_documental.cliente import ModelClient
from procesamiento_documental.ingesta import image_to_data_url

PROJECT_ROOT = Path(__file__).resolve().parents[1]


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


def main() -> None:
    """Clasifica y extrae una imagen con los prompts del proyecto."""
    load_dotenv(PROJECT_ROOT / ".env")
    client = ModelClient.from_env()

    image_path = _find_sample_image()
    image_data_url = image_to_data_url(image_path.read_bytes())

    print(f"Imagen: {image_path.relative_to(PROJECT_ROOT)}")
    document_type, classification = client.classify(image_data_url)
    print(f"\nClasificación ({document_type}, {classification.latency_s:.2f} s):")
    print(classification.content)

    extraction = client.extract(document_type, image_data_url)
    print(f"\nExtracción ({extraction.latency_s:.2f} s):")
    try:
        extraction_result = json.loads(extraction.content)
    except json.JSONDecodeError:
        print("La respuesta de extracción no es JSON válido.")
        print(extraction.content)
    else:
        print(json.dumps(extraction_result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
