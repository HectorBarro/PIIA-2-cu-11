"""Prueba una llamada sencilla a la API de Groq.

Uso desde la raíz del repositorio: ``python -m procesamiento_documental.prueba_api``
"""

import os

from dotenv import load_dotenv
from groq import Groq


def main() -> None:
    """Envía un saludo al modelo configurado y muestra su respuesta."""
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL")

    if not api_key:
        raise RuntimeError("Falta configurar la variable de entorno GROQ_API_KEY.")
    if not model:
        raise RuntimeError("Falta configurar la variable de entorno GROQ_MODEL.")

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Responde brevemente: Hola API"}],
    )

    if not response.choices or response.choices[0].message.content is None:
        raise RuntimeError("La API de Groq no devolvió contenido de texto.")

    print(response.choices[0].message.content)


if __name__ == "__main__":
    main()
