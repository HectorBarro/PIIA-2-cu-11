"""Prueba una llamada multimodal sencilla a la API de Groq.

Uso desde la raíz del repositorio: ``python -m procesamiento_documental.prueba_api``
"""

import base64
import os
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq


def _find_sample_image() -> Path:
    """Devuelve el primer JPEG de data/raw en orden alfabético."""
    project_root = Path(__file__).resolve().parents[2]
    raw_data_dir = project_root / "data" / "raw"
    images = sorted(
        path
        for path in raw_data_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg"}
    )
    if not images:
        raise FileNotFoundError(f"No se encontraron imágenes JPEG en {raw_data_dir}.")
    return images[0]


def main() -> None:
    """Envía una imagen JPEG al modelo configurado y muestra su respuesta."""
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")

    if not api_key:
        raise RuntimeError("Falta configurar la variable de entorno GROQ_API_KEY.")
    if not model:
        raise RuntimeError("Falta configurar la variable de entorno GROQ_MODEL.")

    image_path = _find_sample_image()
    image_base64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Describe brevemente el tipo de documento y la información "
                            "que aparece. No transcribas datos personales."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{image_base64}",
                        },
                    },
                ],
            }
        ],
    )

    if not response.choices or response.choices[0].message.content is None:
        raise RuntimeError("La API de Groq no devolvió contenido para la imagen.")

    print(
        f"Imagen enviada: {image_path.relative_to(Path(__file__).resolve().parents[2])}"
    )
    print(response.choices[0].message.content)


if __name__ == "__main__":
    main()
