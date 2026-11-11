"""Pruebas de integración entre la interfaz y el cliente de Groq, sin red."""

import pytest

from procesamiento_documental import integraciones
from procesamiento_documental.cliente import ModelClient, ModelError, ModelResponse
from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    procesar_documento,
)

JPEG_BYTES = b"\xff\xd8\xff\xe0fake-jpeg"


class FakeModelClient:
    def __init__(self, *, classification_error=None, extraction_content=None):
        self.classification_error = classification_error
        self.extraction_content = extraction_content or '{"patient": {"name": "Ana"}}'
        self.calls = []

    def classify(self, image_data_url):
        self.calls.append(("classify", image_data_url))
        if self.classification_error:
            raise self.classification_error
        return "bill", ModelResponse('{"document_type":"bill"}', 0.1, 10, 2, 1)

    def extract(self, document_type, image_data_url):
        self.calls.append(("extract", document_type, image_data_url))
        return ModelResponse(self.extraction_content, 0.2, 20, 4, 1)


def test_procesar_documento_clasifica_y_devuelve_entidades(monkeypatch):
    client = FakeModelClient()
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    result = procesar_documento(JPEG_BYTES)

    assert result["document_type"] == "bill"
    assert result["entities"] == {"patient": {"name": "Ana"}}
    assert result["classification_confidence"] is None
    assert result["processing_seconds"] >= 0
    assert result["annotated_image"] is None
    assert client.calls == [
        ("classify", "data:image/jpeg;base64,/9j/4GZha2UtanBlZw=="),
        (
            "extract",
            "bill",
            "data:image/jpeg;base64,/9j/4GZha2UtanBlZw==",
        ),
    ]


def test_procesar_documento_indica_error_de_clasificacion(monkeypatch):
    client = FakeModelClient(classification_error=ModelError("API no disponible"))
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento, match="clasificación: API no disponible"):
        procesar_documento(JPEG_BYTES)

    assert [call[0] for call in client.calls] == ["classify"]


def test_procesar_documento_conserva_clasificacion_si_falla_extraccion(monkeypatch):
    client = FakeModelClient()

    def failed_extraction(document_type, image_data_url):
        raise ModelError("cuota agotada", kind="cuota")

    monkeypatch.setattr(client, "extract", failed_extraction)
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento) as captured:
        procesar_documento(JPEG_BYTES)
    assert captured.value.document_type == "bill"
    assert captured.value.error_kind == "cuota"
    assert captured.value.processing_seconds >= 0


def test_procesar_documento_marca_json_incompleto(monkeypatch):
    monkeypatch.setattr(integraciones, "_model_client", lambda: FakeModelClient())

    result = procesar_documento(JPEG_BYTES)

    assert result["json_valid"] is False


@pytest.mark.parametrize("content", ["no es JSON", "[]"])
def test_procesar_documento_rechaza_extraccion_que_no_es_objeto(monkeypatch, content):
    client = FakeModelClient(extraction_content=content)
    monkeypatch.setattr(integraciones, "_model_client", lambda: client)

    with pytest.raises(ErrorProcesamiento, match="extracción"):
        procesar_documento(JPEG_BYTES)


def test_procesar_documento_indica_configuracion_ausente(monkeypatch):
    def missing_configuration(cls):
        raise RuntimeError("Falta configurar GROQ_API_KEY.")

    monkeypatch.setattr(ModelClient, "from_env", classmethod(missing_configuration))

    with pytest.raises(ErrorProcesamiento, match="GROQ_API_KEY"):
        procesar_documento(JPEG_BYTES)


def test_procesar_documento_indica_formato_de_imagen_no_admitido(monkeypatch):
    monkeypatch.setattr(integraciones, "_model_client", lambda: FakeModelClient())

    with pytest.raises(ErrorProcesamiento, match="imagen:.*JPEG o PNG"):
        procesar_documento(b"not an image")
