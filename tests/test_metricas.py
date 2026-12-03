"""Pruebas de comparación, resumen y lectura de métricas sin llamadas externas."""

import csv
import os
from datetime import datetime

import pytest

from procesamiento_documental.cliente import ModelResponse
from procesamiento_documental.ingesta import Document
from procesamiento_documental.metricas import (
    BATCH_FIELDS,
    METRICS_FIELDS,
    MetricsSummary,
    compare_extraction,
    load_aggregate,
    load_batch,
    load_latest_metrics,
    merge_batches,
    summarize_metrics,
    summarize_model_test,
    write_batch,
)
from procesamiento_documental.pipeline import DocumentResult
from procesamiento_documental.validacion import validate_extraction
from script.evaluar_metricas import metrics_row


def test_compara_campos_anidados_y_listas_normalizando_texto():
    reference = {
        "hospital": {"name": "Centro  Norte"},
        "procedures": [{"desc": "Radiografía"}],
        "unused": None,
    }
    prediction = {
        "hospital": {"name": " centro norte "},
        "procedures": [{"desc": "RADIOGRAFÍA"}],
    }

    metrics = compare_extraction(reference, prediction)

    assert (metrics.total, metrics.correct, metrics.missing, metrics.complete) == (
        2,
        2,
        0,
        True,
    )


def test_cuenta_ausentes_e_incorrectos_sin_penalizar_nulos_de_referencia():
    reference = {
        "hospital": {"name": "Centro", "address": "Calle 1"},
        "diagnosis": "A",
        "procedures": [],
        "optional": None,
    }
    prediction = {
        "hospital": {"name": None},
        "diagnosis": "B",
        "procedures": [],
    }

    metrics = compare_extraction(reference, prediction)

    assert (metrics.total, metrics.correct, metrics.missing, metrics.complete) == (
        4,
        1,
        2,
        False,
    )


def test_sin_campos_evaluables_no_cuenta_como_documento_correcto():
    metrics = compare_extraction({"name": None}, {})

    assert metrics.total == 0
    assert not metrics.complete


def _metrics_row(**values):
    row = dict.fromkeys(METRICS_FIELDS, "")
    row.update(documento="doc.jpg", tipo_real="bill", tiempo_s=1.0)
    row.update(values)
    return row


EXAMPLE_ROWS = [
    # Correcto.
    _metrics_row(
        tipo_predicho="bill",
        clasificacion_correcta=True,
        json_valido=True,
        campos_totales=4,
        campos_correctos=4,
        campos_ausentes=0,
        campos_incorrectos=0,
        documento_correcto=True,
        tiempo_s=2.0,
    ),
    # Con campos incorrectos y ausentes.
    _metrics_row(
        tipo_predicho="bill",
        clasificacion_correcta=True,
        json_valido=True,
        campos_totales=5,
        campos_correctos=2,
        campos_ausentes=1,
        campos_incorrectos=2,
        documento_correcto=False,
        tiempo_s=3.0,
    ),
    # JSON inválido sin objeto.
    _metrics_row(
        tipo_predicho="discharge_summary",
        clasificacion_correcta=False,
        json_valido=False,
        tiempo_s=4.0,
    ),
    # Fallo de clasificación por cuota.
    _metrics_row(etapa_error="classification", tipo_error="cuota", tiempo_s=0.5),
    # Fallo de extracción por API.
    _metrics_row(
        tipo_predicho="bill",
        clasificacion_correcta=True,
        etapa_error="extraction",
        tipo_error="api",
        tiempo_s=0.5,
    ),
]


def test_summarize_metrics_cuenta_cada_caso():
    summary = summarize_metrics(EXAMPLE_ROWS)

    assert summary == MetricsSummary(
        documents=5,
        classified=4,
        correct_classifications=3,
        extracted=2,
        total_fields=9,
        correct_fields=6,
        missing_fields=1,
        incorrect_fields=2,
        complete_documents=1,
        invalid_json=1,
        api_failures=2,
        failures_by_kind={"cuota": 1, "api": 1},
        mean_seconds=2.0,
    )


def test_summarize_metrics_sin_filas():
    summary = summarize_metrics([])

    assert summary.documents == 0
    assert summary.classified == 0
    assert summary.correct_fields == 0
    assert summary.failures_by_kind == {}
    assert summary.mean_seconds is None


def _write_report(path, rows, fields=METRICS_FIELDS):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_load_latest_metrics_elige_por_la_fecha_del_nombre(tmp_path):
    newest = tmp_path / "metricas_20261112-090000-000000.csv"
    for name in (
        "metricas_20261110-120000-000000.csv",
        newest.name,
        "metricas_20261111-120000-000000.csv",
    ):
        _write_report(tmp_path / name, EXAMPLE_ROWS[:1])
    # El más reciente por nombre es el más antiguo por fecha de modificación.
    os.utime(newest, (0, 0))

    report = load_latest_metrics(tmp_path)

    assert report.path == newest
    assert report.created_at == datetime(2026, 11, 12, 9, 0, 0)


def test_las_filas_vuelven_iguales_tras_guardarlas(tmp_path):
    image = tmp_path / "bill.jpg"
    image.write_bytes(b"\xff\xd8\xfftest")
    document = Document(image, "bill", {"name": "Referencia", "total": 3})
    response = ModelResponse('{"name":"referencia","total":null}', 0.1, 1, 1, 1)
    result = DocumentResult(
        document_type="bill",
        classification=response,
        extraction=response,
        validation=validate_extraction("bill", response.content),
        error=None,
        error_stage=None,
        failed_generation=None,
        attempts=2,
    )
    rows = [metrics_row(document, result, 1.25), *EXAMPLE_ROWS]
    _write_report(tmp_path / "metricas_20261112-090000-000000.csv", rows)

    report = load_latest_metrics(tmp_path)

    assert report.rows == rows
    assert summarize_metrics(report.rows) == summarize_metrics(rows)


def test_load_latest_metrics_sin_reportes(tmp_path):
    (tmp_path / "prueba_modelo_20261112-0900.csv").write_text("x", encoding="utf-8")

    assert load_latest_metrics(tmp_path) is None


def test_load_latest_metrics_rechaza_otra_cabecera(tmp_path):
    path = tmp_path / "metricas_20261112-090000-000000.csv"
    _write_report(path, [], fields=["documento", "otra"])

    with pytest.raises(ValueError, match=path.name):
        load_latest_metrics(tmp_path)


def _batch_row(batch, document, model="modelo", prompt_version="1.3"):
    return {
        **dict.fromkeys(BATCH_FIELDS, ""),
        "lote": batch,
        "integrante": 1,
        "fecha": "2026-12-04",
        "modelo": model,
        "prompt_version": prompt_version,
        "documento": document,
        "tipo_real": "bill",
        "tipo_predicho": "bill",
        "clasificacion_correcta": True,
        "json_valido": True,
        "campos_totales": 3,
        "campos_correctos": 2,
        "campos_ausentes": 1,
        "campos_incorrectos": 0,
        "documento_correcto": False,
        "tiempo_s": 2.5,
        "classification_latency_s": 0.5,
        "extraction_latency_s": 1.25,
        "input_tokens": 4000,
        "output_tokens": 300,
        "attempts": 2,
    }


def test_un_lote_vuelve_igual_tras_escribirlo_y_leerlo(tmp_path):
    rows = [_batch_row(1, "a.jpg"), _batch_row(1, "b.jpg") | {"tipo_error": "cuota"}]
    path = tmp_path / "lote_01.csv"

    write_batch(path, rows)

    assert load_batch(path) == rows


def test_merge_batches_junta_y_ordena_los_lotes(tmp_path):
    write_batch(tmp_path / "lote_02.csv", [_batch_row(2, "c.jpg")])
    write_batch(
        tmp_path / "lote_01.csv", [_batch_row(1, "b.jpg"), _batch_row(1, "a.jpg")]
    )

    rows = merge_batches(tmp_path)

    assert [(row["lote"], row["documento"]) for row in rows] == [
        (1, "a.jpg"),
        (1, "b.jpg"),
        (2, "c.jpg"),
    ]


def test_merge_batches_rechaza_un_documento_repetido(tmp_path):
    write_batch(tmp_path / "lote_01.csv", [_batch_row(1, "a.jpg")])
    write_batch(tmp_path / "lote_02.csv", [_batch_row(2, "a.jpg")])

    with pytest.raises(ValueError, match="a.jpg"):
        merge_batches(tmp_path)


@pytest.mark.parametrize("other", [{"model": "otro-modelo"}, {"prompt_version": "9.9"}])
def test_merge_batches_no_mezcla_mediciones_distintas(tmp_path, other):
    write_batch(tmp_path / "lote_01.csv", [_batch_row(1, "a.jpg")])
    write_batch(tmp_path / "lote_02.csv", [_batch_row(2, "b.jpg", **other)])

    with pytest.raises(ValueError, match="no son comparables"):
        merge_batches(tmp_path)


def test_merge_batches_rechaza_otra_cabecera(tmp_path):
    (tmp_path / "lote_01.csv").write_text("documento\na.jpg\n", encoding="utf-8")

    with pytest.raises(ValueError, match="lote_01.csv"):
        merge_batches(tmp_path)


def test_load_aggregate_sin_fichero_devuelve_none(tmp_path):
    assert load_aggregate(tmp_path / "evaluacion_agregada.csv") is None


def test_summarize_model_test_calcula_acierto_latencia_y_tokens():
    rows = [
        {
            "real_type": "bill",
            "predicted_type": "bill",
            "json_valid": True,
            "error_stage": "",
            "classification_latency_s": 1.0,
            "extraction_latency_s": float(index),
            "input_tokens": 10,
            "output_tokens": 1,
        }
        for index in range(1, 20)
    ] + [
        {
            "real_type": "bill",
            "predicted_type": "",
            "json_valid": False,
            "error_stage": "classification",
            "classification_latency_s": "",
            "extraction_latency_s": "",
            "input_tokens": 0,
            "output_tokens": 0,
        }
    ]

    summary = summarize_model_test(rows)

    assert summary.documents == 20
    assert summary.correct_classifications == 19
    assert summary.valid_json == 19
    assert summary.latencies == 19
    assert summary.p95_latency_s == 20.0
    assert summary.mean_latency_s == pytest.approx(11.0)
    assert summary.errors_by_stage == {"classification": 1}
    assert (summary.input_tokens, summary.output_tokens) == (190, 19)
