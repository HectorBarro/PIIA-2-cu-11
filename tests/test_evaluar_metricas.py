"""Pruebas del registro de métricas sin enviar imágenes a la API."""

from procesamiento_documental.cliente import ModelError, ModelResponse
from procesamiento_documental.ingesta import Document
from script.evaluar_metricas import evaluate_document


class FakeClient:
    def __init__(self, content=None, error=None):
        self.content = content
        self.error = error

    def classify(self, image):
        return "bill", ModelResponse('{"document_type":"bill"}', 0.1, 0, 0, 1)

    def extract(self, document_type, image):
        if self.error:
            raise self.error
        return ModelResponse(self.content, 0.1, 0, 0, 1)


def test_evaluacion_cuenta_campos_sin_guardar_los_valores(tmp_path):
    image = tmp_path / "bill.jpg"
    image.write_bytes(b"\xff\xd8\xfftest")
    document = Document(image, "bill", {"name": "referencia"})

    row = evaluate_document(FakeClient('{"name":"REFERENCIA"}'), document)

    assert row["clasificacion_correcta"] is True
    assert row["json_valido"] is False
    assert row["campos_correctos"] == 1
    assert row["documento_correcto"] is True
    assert "referencia" not in repr(row).lower()


def test_evaluacion_separa_error_de_api_y_conserva_clasificacion(tmp_path):
    image = tmp_path / "bill.jpg"
    image.write_bytes(b"\xff\xd8\xfftest")
    document = Document(image, "bill", {"name": "referencia"})

    row = evaluate_document(
        FakeClient(error=ModelError("cuota agotada", kind="cuota")), document
    )

    assert row["clasificacion_correcta"] is True
    assert row["campos_totales"] == ""
    assert row["json_valido"] == ""
    assert row["tipo_error"] == "cuota"
    assert row["tiempo_s"] >= 0
