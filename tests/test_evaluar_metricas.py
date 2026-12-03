"""Pruebas de la ejecución conjunta de métricas y prueba del modelo, sin red."""

import csv
from collections import Counter

import pytest

from procesamiento_documental.cliente import ModelError, ModelResponse
from procesamiento_documental.ingesta import (
    Document,
    batch_documents,
    load_dataset,
    sample_documents,
)
from procesamiento_documental.metricas import (
    DEFAULT_INPUT_PRICE,
    DEFAULT_OUTPUT_PRICE,
    METRICS_FIELDS,
    load_batch,
    write_batch,
)
from procesamiento_documental.prompts import PROMPT_VERSION
from script import agregar_evaluacion, evaluar_metricas
from script.evaluar_metricas import COLUMNS, evaluate_document


class FakeClient:
    model = "modelo-de-prueba"

    def __init__(self, content=None, error=None):
        self.content = content
        self.error = error
        self.classify_calls = 0
        self.extract_calls = 0

    def classify(self, image):
        self.classify_calls += 1
        return "bill", ModelResponse('{"document_type":"bill"}', 0.1, 10, 2, 1)

    def extract(self, document_type, image):
        self.extract_calls += 1
        if self.error:
            raise self.error
        return ModelResponse(self.content, 0.2, 20, 5, 1)


def _document(tmp_path, name="bill.jpg"):
    image = tmp_path / name
    image.write_bytes(b"\xff\xd8\xfftest")
    return Document(image, "bill", {"name": "referencia"})


def test_evaluacion_cuenta_campos_sin_guardar_los_valores(tmp_path):
    rows = evaluate_document(FakeClient('{"name":"REFERENCIA"}'), _document(tmp_path))

    row = rows.metrics
    assert row["clasificacion_correcta"] is True
    assert row["json_valido"] is False
    assert row["campos_correctos"] == 1
    assert row["documento_correcto"] is True
    assert "referencia" not in repr(row).lower()


def test_evaluacion_separa_error_de_api_y_conserva_clasificacion(tmp_path):
    client = FakeClient(error=ModelError("cuota agotada", kind="cuota"))

    rows = evaluate_document(client, _document(tmp_path))

    assert rows.metrics["clasificacion_correcta"] is True
    assert rows.metrics["campos_totales"] == ""
    assert rows.metrics["json_valido"] == ""
    assert rows.metrics["tipo_error"] == "cuota"
    assert rows.metrics["tiempo_s"] >= 0
    assert rows.model_test["error_stage"] == "extraction"
    assert rows.model_test["json_valid"] is False
    assert rows.model_test["predicted_type"] == "bill"


def test_un_documento_se_procesa_una_vez_y_da_las_dos_filas(tmp_path):
    client = FakeClient('{"name":"REFERENCIA"}')

    rows = evaluate_document(client, _document(tmp_path))

    assert client.classify_calls == 1
    assert client.extract_calls == 1
    assert list(rows.metrics) == METRICS_FIELDS
    assert list(rows.model_test) == COLUMNS
    assert rows.model_test["predicted_type"] == "bill"
    assert rows.model_test["input_tokens"] == 30
    assert rows.model_test["output_tokens"] == 7
    assert rows.model_test["attempts"] == 2
    assert rows.model_test["extraction_raw"] == '{"name":"REFERENCIA"}'


def test_un_fallo_inesperado_queda_en_las_dos_filas(tmp_path):
    document = Document(tmp_path / "no-existe.jpg", "bill", {"name": "referencia"})

    rows = evaluate_document(FakeClient(), document)

    assert rows.metrics["etapa_error"] == "script"
    assert rows.metrics["tipo_error"] == "FileNotFoundError"
    assert rows.model_test["error_stage"] == "script"
    assert rows.model_test["error"].startswith("FileNotFoundError")


def test_una_ejecucion_escribe_los_dos_csv(tmp_path, monkeypatch, capsys):
    client = FakeClient('{"name":"REFERENCIA"}')
    documents = [_document(tmp_path, "a.jpg"), _document(tmp_path, "b.jpg")]
    output_dir = tmp_path / "output"
    monkeypatch.setattr(evaluar_metricas, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(evaluar_metricas, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(evaluar_metricas, "load_dotenv", lambda path: None)
    monkeypatch.setattr(evaluar_metricas.ModelClient, "from_env", lambda: client)
    monkeypatch.setattr(evaluar_metricas, "load_dataset", lambda: documents)
    monkeypatch.setattr(
        evaluar_metricas, "sample_documents", lambda dataset, per_type, seed: dataset
    )

    evaluar_metricas.main(["--precio-entrada", "1", "--precio-salida", "2"])

    assert client.classify_calls == 2
    assert client.extract_calls == 2
    [metrics_path] = output_dir.glob("metricas_*.csv")
    [model_test_path] = output_dir.glob("prueba_modelo_*.csv")
    with metrics_path.open(encoding="utf-8", newline="") as stream:
        metrics = list(csv.DictReader(stream))
    with model_test_path.open(encoding="utf-8", newline="") as stream:
        model_test = list(csv.DictReader(stream))
    assert [row["documento"] for row in metrics] == ["a.jpg", "b.jpg"]
    assert [row["filename"] for row in model_test] == ["a.jpg", "b.jpg"]
    output = capsys.readouterr().out
    assert "Clasificaciones correctas: 2/2" in output
    assert "Objetivos de calidad:" in output


@pytest.fixture
def sample_spy(tmp_path, monkeypatch):
    """Ejecuta `main()` sin red y devuelve los documentos que llegó a procesar."""
    processed = []

    def fake_evaluate(client, document):
        processed.append(document)
        return evaluate_document(FakeClient('{"name":"x"}'), _document(tmp_path))

    monkeypatch.setattr(evaluar_metricas, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(evaluar_metricas, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(evaluar_metricas, "load_dotenv", lambda path: None)
    monkeypatch.setattr(
        evaluar_metricas.ModelClient, "from_env", lambda: FakeClient('{"name":"x"}')
    )
    monkeypatch.setattr(evaluar_metricas, "evaluate_document", fake_evaluate)
    return processed


def test_sin_argumentos_la_muestra_es_de_12_por_tipo(sample_spy, capsys):
    evaluar_metricas.main([])

    expected = sample_documents(load_dataset(), per_type=12, seed=42)
    assert [doc.image_path for doc in sample_spy] == [
        doc.image_path for doc in expected
    ]
    assert Counter(doc.document_type for doc in sample_spy) == {
        "bill": 12,
        "discharge_summary": 12,
    }
    assert "USD las 1000 imágenes" in capsys.readouterr().out


def test_per_type_cambia_el_numero_de_cada_tipo(sample_spy):
    evaluar_metricas.main(["--per-type", "3"])

    assert Counter(doc.document_type for doc in sample_spy) == {
        "bill": 3,
        "discharge_summary": 3,
    }


@pytest.mark.parametrize(
    "argv",
    [
        ["--per-type", "0"],
        ["--per-type", "dos"],
        ["--precio-entrada", "caro"],
    ],
)
def test_argumentos_invalidos_terminan_con_error(argv):
    with pytest.raises(SystemExit) as exit_info:
        evaluar_metricas._parse_args(argv)

    assert exit_info.value.code == 2


def test_con_precios_calcula_el_coste(sample_spy, capsys):
    evaluar_metricas.main(
        ["--per-type", "1", "--precio-entrada", "1", "--precio-salida", "2"]
    )

    assert "USD la muestra" in capsys.readouterr().out


def _model_test_row(input_tokens):
    """Fila de prueba del modelo correcta, rápida y con `input_tokens` de entrada."""
    return {
        "real_type": "bill",
        "predicted_type": "bill",
        "json_valid": True,
        "error_stage": "",
        "classification_latency_s": 1.0,
        "extraction_latency_s": 1.0,
        "input_tokens": input_tokens,
        "output_tokens": 0,
    }


def _verdict(capsys, rows, input_price=None, output_price=None):
    evaluar_metricas._print_model_test_summary(
        rows, "modelo-de-prueba", input_price, output_price
    )
    [line] = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("Objetivos de calidad:")
    ]
    return line.removeprefix("Objetivos de calidad: ")


def test_sin_precios_los_objetivos_quedan_sin_comprobar(capsys):
    verdict = _verdict(capsys, [_model_test_row(10_000)])

    assert verdict == "SIN COMPROBAR: falta el coste"


def test_sin_precios_y_fallando_la_calidad_no_se_cumplen(capsys):
    row = _model_test_row(10_000) | {"json_valid": False}

    assert _verdict(capsys, [row]) == "NO CUMPLIDOS"


def test_un_coste_de_mas_de_10_usd_no_cumple_los_objetivos(capsys):
    # 10 000 tokens a 1,1 USD/M: 0,011 USD por imagen, 11 USD las 1000.
    verdict = _verdict(capsys, [_model_test_row(10_000)], 1.1, 1.0)

    assert verdict == "NO CUMPLIDOS"


def test_un_coste_de_10_usd_o_menos_cumple_los_objetivos(capsys):
    # 10 000 tokens a 1 USD/M: 0,01 USD por imagen, 10 USD las 1000.
    verdict = _verdict(capsys, [_model_test_row(10_000)], 1.0, 1.0)

    assert verdict == "CUMPLIDOS"


# --- Evaluación ampliada: lotes ---


@pytest.fixture
def batch_run(tmp_path, monkeypatch):
    """`main()` sin red con un dataset de 4 documentos por tipo y lotes de 2."""
    client = FakeClient('{"name":"REFERENCIA"}')
    documents = []
    for document_type in ("bill", "discharge_summary"):
        for index in range(4):
            image = tmp_path / f"{document_type}_{index}.jpg"
            image.write_bytes(b"\xff\xd8\xfftest")
            documents.append(Document(image, document_type, {"name": "referencia"}))
    batch_dir = tmp_path / "resultados" / "evaluacion"
    monkeypatch.setattr(evaluar_metricas, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(evaluar_metricas, "BATCH_DIR", batch_dir)
    monkeypatch.setattr(evaluar_metricas, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(evaluar_metricas, "BATCH_PER_TYPE", 2)
    monkeypatch.setattr(evaluar_metricas, "load_dotenv", lambda path: None)
    monkeypatch.setattr(evaluar_metricas.ModelClient, "from_env", lambda: client)
    monkeypatch.setattr(evaluar_metricas, "load_dataset", lambda: documents)
    return client, batch_dir


def test_un_lote_se_guarda_en_resultados(batch_run, capsys):
    client, batch_dir = batch_run

    evaluar_metricas.main(["--integrante", "2", "--dia", "1", "--per-type", "2"])

    rows = load_batch(batch_dir / "lote_02.csv")
    assert len(rows) == 4
    assert {row["lote"] for row in rows} == {2}
    assert {row["integrante"] for row in rows} == {2}
    assert {row["modelo"] for row in rows} == {"modelo-de-prueba"}
    assert {row["prompt_version"] for row in rows} == {PROMPT_VERSION}
    assert client.classify_calls == 4
    assert "lote 2" in capsys.readouterr().out


def test_relanzar_un_lote_solo_repite_los_fallos(batch_run):
    client, batch_dir = batch_run
    evaluar_metricas.main(["--integrante", "1", "--dia", "1", "--per-type", "2"])
    path = batch_dir / "lote_01.csv"
    rows = load_batch(path)
    rows[1] |= {"etapa_error": "classification", "tipo_error": "cuota"}
    write_batch(path, rows)

    evaluar_metricas.main(["--integrante", "1", "--dia", "1", "--per-type", "2"])

    assert client.classify_calls == 5
    rows_after = load_batch(path)
    assert [row["documento"] for row in rows_after] == [
        row["documento"] for row in rows
    ]
    assert not any(row["etapa_error"] for row in rows_after)


def test_un_lote_de_otro_modelo_no_se_toca(batch_run):
    client, batch_dir = batch_run
    evaluar_metricas.main(["--integrante", "1", "--dia", "1", "--per-type", "2"])
    path = batch_dir / "lote_01.csv"
    client.model = "otro-modelo"
    before = path.read_bytes()

    with pytest.raises(SystemExit, match="modelo-de-prueba"):
        evaluar_metricas.main(["--integrante", "1", "--dia", "1", "--per-type", "2"])

    assert path.read_bytes() == before


def test_lotes_de_distintos_integrantes_no_comparten_documentos(batch_run):
    _, batch_dir = batch_run
    evaluar_metricas.main(["--integrante", "1", "--dia", "1", "--per-type", "2"])
    evaluar_metricas.main(["--integrante", "2", "--dia", "1", "--per-type", "2"])

    first = {row["documento"] for row in load_batch(batch_dir / "lote_01.csv")}
    second = {row["documento"] for row in load_batch(batch_dir / "lote_02.csv")}
    assert first and second and not first & second


@pytest.mark.parametrize(
    "argv",
    [
        ["--integrante", "1"],
        ["--dia", "1"],
        ["--integrante", "4", "--dia", "1"],
        ["--integrante", "1", "--dia", "0"],
        ["--integrante", "1", "--dia", "1", "--per-type", "11"],
    ],
)
def test_argumentos_de_lote_invalidos(argv):
    with pytest.raises(SystemExit) as exit_info:
        evaluar_metricas._parse_args(argv)

    assert exit_info.value.code == 2


def test_el_agregador_junta_los_lotes(batch_run, monkeypatch, capsys):
    _, batch_dir = batch_run
    evaluar_metricas.main(["--integrante", "1", "--dia", "1", "--per-type", "2"])
    evaluar_metricas.main(["--integrante", "2", "--dia", "1", "--per-type", "2"])
    aggregate_path = batch_dir.parent / "evaluacion_agregada.csv"
    monkeypatch.setattr(agregar_evaluacion, "BATCH_DIR", batch_dir)
    monkeypatch.setattr(agregar_evaluacion, "AGGREGATE_PATH", aggregate_path)
    monkeypatch.setattr(agregar_evaluacion, "PROJECT_ROOT", batch_dir.parents[1])
    capsys.readouterr()

    agregar_evaluacion.main([])

    rows = load_batch(aggregate_path)
    assert [row["lote"] for row in rows] == [1] * 4 + [2] * 4
    output = capsys.readouterr().out
    assert "8 documentos de 2 lotes" in output
    assert "Clasificaciones correctas:" in output
    assert "Objetivos de calidad:" in output


def test_el_agregador_sin_lotes_avisa(tmp_path, monkeypatch):
    monkeypatch.setattr(agregar_evaluacion, "BATCH_DIR", tmp_path / "evaluacion")
    monkeypatch.setattr(agregar_evaluacion, "PROJECT_ROOT", tmp_path)

    with pytest.raises(SystemExit, match="No hay lotes"):
        agregar_evaluacion.main([])


def test_sin_argumentos_usa_los_precios_por_defecto():
    args = evaluar_metricas._parse_args([])

    assert (args.precio_entrada, args.precio_salida) == (
        DEFAULT_INPUT_PRICE,
        DEFAULT_OUTPUT_PRICE,
    )


def test_un_precio_cambia_solo_ese_precio():
    args = evaluar_metricas._parse_args(["--precio-salida", "2"])

    assert (args.precio_entrada, args.precio_salida) == (DEFAULT_INPUT_PRICE, 2.0)


def test_un_lote_tiene_10_documentos_de_cada_tipo(sample_spy, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluar_metricas, "BATCH_DIR", tmp_path / "evaluacion")

    evaluar_metricas.main(["--integrante", "1", "--dia", "1"])

    expected = batch_documents(load_dataset(), 1, 10, seed=42)
    assert [doc.image_path for doc in sample_spy] == [
        doc.image_path for doc in expected
    ]
    assert Counter(doc.document_type for doc in sample_spy) == {
        "bill": 10,
        "discharge_summary": 10,
    }
