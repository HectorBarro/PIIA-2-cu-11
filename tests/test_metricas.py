"""Pruebas de comparación, resumen y lectura de métricas sin llamadas externas."""

import csv
import os
from datetime import datetime

import pytest

from procesamiento_documental.cliente import ModelResponse
from procesamiento_documental.ingesta import Document
from procesamiento_documental.metricas import (
    METRICS_FIELDS,
    MetricsSummary,
    compare_extraction,
    load_latest_metrics,
    summarize_metrics,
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
