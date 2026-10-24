

'''La imagen y los datos médicos extraídos se envían a Groq.
La clasificación inválida detiene el proceso; si la respuesta de extracción no es JSON, 
el script lo indica y muestra la respuesta original.
'''

import pytest

from procesamiento_documental.prompts import (
    CLASSIFICATION_SCHEMA,
    DOCUMENT_TYPES,
    build_classification_request,
    build_extraction_request,
)

IMAGE_URL = "data:image/jpeg;base64,AAAA"
SAMPLE_SCHEMA = {"type": "object", "properties": {}}


def test_classification_request_uses_enum_schema():
    messages, response_format = build_classification_request(IMAGE_URL)

    assert messages[0]["role"] == "system"
    assert messages[1]["content"][1]["image_url"]["url"] == IMAGE_URL
    assert response_format["json_schema"]["schema"] == CLASSIFICATION_SCHEMA
    assert response_format["json_schema"]["strict"] is True


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_extraction_request_names_schema_after_document_type(document_type):
    _, response_format = build_extraction_request(
        document_type, IMAGE_URL, SAMPLE_SCHEMA
    )

    assert response_format["json_schema"]["name"] == f"{document_type}_extraction"
    assert response_format["json_schema"]["schema"] == SAMPLE_SCHEMA


@pytest.mark.parametrize("invalid_type", ["", "invoice", "BILL", None])
def test_extraction_request_rejects_unknown_document_type(invalid_type):
    with pytest.raises(ValueError):
        build_extraction_request(invalid_type, IMAGE_URL, SAMPLE_SCHEMA)
