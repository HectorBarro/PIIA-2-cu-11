"""Prueba el modelo de `GROQ_MODEL` y evalúa sus métricas en una sola ejecución.

Desde la raíz del repositorio:
    python script/evaluar_metricas.py [--per-type N]
        [--precio-entrada <USD/M> --precio-salida <USD/M>]

Procesa 12 facturas y 12 informes de alta (semilla 42; `--per-type` cambia el número
de cada tipo) llamando a Groq una sola vez por documento, y con ese mismo resultado
escribe dos CSV en `output/`:

- `prueba_modelo_<AAAAMMDD-HHMM>.csv`: clasificación, validez del JSON, latencia,
  tokens y coste, para comprobar si el modelo cumple los objetivos de calidad.
- `metricas_<AAAAMMDD-HHMMSS-ffffff>.csv`: conteos de campos frente a la verdad de
  referencia, sin guardar los valores.

Al terminar imprime el resumen de las métricas, el de la prueba y si se cumplen
los objetivos. Los precios de Groq, en USD por millón de tokens, son opcionales:
sin ellos no se calcula el coste, y los objetivos quedan sin comprobar si los
demás se cumplen.
"""

import argparse
import csv
import math
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from procesamiento_documental.cliente import ModelClient
from procesamiento_documental.ingesta import (
    Document,
    image_to_data_url,
    load_dataset,
    sample_documents,
)
from procesamiento_documental.metricas import (
    METRICS_FIELDS,
    compare_extraction,
    summarize_metrics,
)
from procesamiento_documental.pipeline import DocumentResult, process_document
from procesamiento_documental.prompts import PROMPT_VERSION

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "output"

PER_TYPE = 12
SEED = 42
DATASET_SIZE = 1000
STAGE_SCRIPT = "script"

# Objetivos de calidad del modelo. No deciden si se usa: es el único de Groq con
# visión y modo JSON.
MIN_CLASSIFICATION_ACCURACY = 0.95
MIN_VALID_JSON_RATE = 0.90
MAX_P95_LATENCY_S = 10.0
MAX_DATASET_COST_USD = 10.0

COLUMNS = [
    "filename",
    "real_type",
    "predicted_type",
    "json_valid",
    "error_stage",
    "error",
    "classification_latency_s",
    "extraction_latency_s",
    "input_tokens",
    "output_tokens",
    "attempts",
    "missing_fields",
    "extraction_raw",
]


@dataclass(frozen=True)
class DocumentRows:
    """Las dos filas que deja un documento procesado una sola vez."""

    metrics: dict
    model_test: dict


def evaluate_document(client: ModelClient, document: Document) -> DocumentRows:
    """Procesa un documento una vez y devuelve su fila de métricas y la de la prueba.

    Un fallo inesperado se anota en las dos filas con la etapa `script` y no detiene
    la ejecución.
    """
    started_at = perf_counter()
    try:
        image = image_to_data_url(document.image_path.read_bytes())
        started_at = perf_counter()
        result = process_document(client, image)
    except Exception as error:  # cualquier fallo: se sigue con el siguiente documento
        elapsed = perf_counter() - started_at
        return DocumentRows(
            metrics=_failed_metrics_row(document, error, elapsed),
            model_test=_failed_model_test_row(document, error),
        )
    elapsed = perf_counter() - started_at
    return DocumentRows(
        metrics=metrics_row(document, result, elapsed),
        model_test=model_test_row(document, result),
    )


def metrics_row(document: Document, result: DocumentResult, elapsed: float) -> dict:
    """Fila del CSV de métricas: solo indicadores, sin datos extraídos."""
    row = dict.fromkeys(METRICS_FIELDS, "")
    row.update(
        documento=document.filename,
        tipo_real=document.document_type,
        tipo_predicho=result.document_type or "",
        etapa_error=result.error_stage or "",
        tipo_error=result.error_kind or "",
        tiempo_s=round(elapsed, 3),
    )
    if result.document_type is not None:
        row["clasificacion_correcta"] = result.document_type == document.document_type
    if result.validation is not None:
        row["json_valido"] = result.validation.is_valid
        if result.validation.data is not None:
            metrics = compare_extraction(document.ground_truth, result.validation.data)
            row.update(
                campos_totales=metrics.total,
                campos_correctos=metrics.correct,
                campos_ausentes=metrics.missing,
                campos_incorrectos=metrics.total - metrics.correct - metrics.missing,
                documento_correcto=metrics.complete,
            )
    elif result.failed_generation is not None:
        row["json_valido"] = False
    return row


def model_test_row(document: Document, result: DocumentResult) -> dict:
    """Fila del CSV de la prueba del modelo."""
    row = _empty_model_test_row(document)
    responses = [r for r in (result.classification, result.extraction) if r]
    row.update(
        predicted_type=result.document_type or "",
        error_stage=result.error_stage or "",
        error=result.error or "",
        input_tokens=sum(r.input_tokens for r in responses),
        output_tokens=sum(r.output_tokens for r in responses),
        attempts=result.attempts,
        extraction_raw=result.failed_generation or "",
    )
    if result.classification:
        row["classification_latency_s"] = round(result.classification.latency_s, 3)
    if result.extraction:
        row["extraction_latency_s"] = round(result.extraction.latency_s, 3)
        row["extraction_raw"] = result.extraction.content
    if result.validation:
        row["json_valid"] = result.validation.is_valid
        row["missing_fields"] = ";".join(result.validation.missing_fields)
    return row


def _empty_model_test_row(document: Document) -> dict:
    row = dict.fromkeys(COLUMNS, "")
    row.update(
        filename=document.filename,
        real_type=document.document_type,
        json_valid=False,
        input_tokens=0,
        output_tokens=0,
        attempts=0,
    )
    return row


def _failed_metrics_row(document: Document, error: Exception, elapsed: float) -> dict:
    row = dict.fromkeys(METRICS_FIELDS, "")
    row.update(
        documento=document.filename,
        tipo_real=document.document_type,
        etapa_error=STAGE_SCRIPT,
        tipo_error=type(error).__name__,
        tiempo_s=round(elapsed, 3),
    )
    return row


def _failed_model_test_row(document: Document, error: Exception) -> dict:
    row = _empty_model_test_row(document)
    row.update(error_stage=STAGE_SCRIPT, error=f"{type(error).__name__}: {error}")
    return row


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    load_dotenv(PROJECT_ROOT / ".env")
    try:
        client = ModelClient.from_env()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error

    sample = sample_documents(load_dataset(), per_type=args.per_type, seed=SEED)
    OUTPUT_DIR.mkdir(exist_ok=True)
    started_at = datetime.now()
    metrics_path = OUTPUT_DIR / f"metricas_{started_at:%Y%m%d-%H%M%S-%f}.csv"
    model_test_path = OUTPUT_DIR / f"prueba_modelo_{started_at:%Y%m%d-%H%M}.csv"
    metrics_rows = []
    model_test_rows = []
    with (
        metrics_path.open("x", encoding="utf-8", newline="") as metrics_file,
        model_test_path.open("w", encoding="utf-8", newline="") as model_test_file,
    ):
        metrics_writer = csv.DictWriter(metrics_file, fieldnames=METRICS_FIELDS)
        model_test_writer = csv.DictWriter(model_test_file, fieldnames=COLUMNS)
        metrics_writer.writeheader()
        model_test_writer.writeheader()
        for position, document in enumerate(sample, start=1):
            rows = evaluate_document(client, document)
            metrics_writer.writerow(rows.metrics)
            model_test_writer.writerow(rows.model_test)
            metrics_file.flush()
            model_test_file.flush()
            metrics_rows.append(rows.metrics)
            model_test_rows.append(rows.model_test)
            status = rows.model_test["error_stage"] or (
                "ok" if rows.model_test["json_valid"] else "no válido"
            )
            print(f"[{position}/{len(sample)}] {document.filename}: {status}")

    print("\n== Métricas frente a la referencia ==")
    _print_metrics_summary(metrics_rows)
    print("\n== Prueba del modelo ==")
    _print_model_test_summary(
        model_test_rows, client.model, args.precio_entrada, args.precio_salida
    )
    print(f"\nResultados: {metrics_path.relative_to(PROJECT_ROOT)}")
    print(f"            {model_test_path.relative_to(PROJECT_ROOT)}")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--per-type",
        type=_positive_int,
        default=PER_TYPE,
        help=f"documentos de cada tipo (por defecto, {PER_TYPE})",
    )
    parser.add_argument(
        "--precio-entrada",
        type=float,
        help="USD por millón de tokens de entrada (opcional, con --precio-salida)",
    )
    parser.add_argument(
        "--precio-salida",
        type=float,
        help="USD por millón de tokens de salida (opcional, con --precio-entrada)",
    )
    args = parser.parse_args(argv)
    if (args.precio_entrada is None) != (args.precio_salida is None):
        parser.error("--precio-entrada y --precio-salida van juntos")
    return args


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        number = 0
    if number <= 0:
        raise argparse.ArgumentTypeError("debe ser un entero mayor que 0")
    return number


def _print_metrics_summary(rows: list[dict]) -> None:
    summary = summarize_metrics(rows)
    print(
        "Clasificaciones correctas: "
        f"{summary.correct_classifications}/{summary.classified}"
    )
    print(f"Campos correctos: {summary.correct_fields}/{summary.total_fields}")
    print(
        f"Campos ausentes: {summary.missing_fields}; "
        f"incorrectos: {summary.incorrect_fields}"
    )
    print(f"Documentos completos: {summary.complete_documents}/{summary.extracted}")
    print(
        f"JSON inválidos: {summary.invalid_json}; fallos de API: {summary.api_failures}"
    )
    print(f"Fallos por tipo: {summary.failures_by_kind}")
    if summary.mean_seconds is not None:
        print(f"Tiempo medio por documento: {summary.mean_seconds:.2f} s")


def _print_model_test_summary(
    rows: list[dict],
    model: str,
    input_price: float | None,
    output_price: float | None,
) -> None:
    total = len(rows)
    correct = sum(row["predicted_type"] == row["real_type"] for row in rows)
    valid = sum(row["json_valid"] for row in rows)
    # Solo las imágenes con las dos llamadas correctas tienen latencia completa.
    latencies = sorted(
        row["classification_latency_s"] + row["extraction_latency_s"]
        for row in rows
        if row["extraction_latency_s"] != ""
    )
    errors = Counter(row["error_stage"] for row in rows if row["error_stage"])
    accuracy = correct / total
    valid_rate = valid / total
    p95 = _percentile_95(latencies)

    print(f"Modelo: {model} · PROMPT_VERSION {PROMPT_VERSION}")
    print(f"Acierto en clasificación: {correct}/{total} ({accuracy:.1%})")
    print(f"JSON válidos: {valid}/{total} ({valid_rate:.1%})")
    if latencies:
        mean = sum(latencies) / len(latencies)
        print(
            f"Latencia por imagen ({len(latencies)} con las dos llamadas correctas): "
            f"media {mean:.2f} s, p95 {p95:.2f} s"
        )
    else:
        print("Latencia por imagen: sin imágenes con las dos llamadas correctas")
    stages = ", ".join(f"{stage}: {count}" for stage, count in sorted(errors.items()))
    print(f"Errores por etapa: {stages or 'ninguno'}")
    dataset_cost = None
    if input_price is None or output_price is None:
        print("Coste estimado: sin calcular (pasa --precio-entrada y --precio-salida)")
    else:
        # Los tokens de las llamadas que Groq rechaza no se conocen: no entran.
        cost = (
            sum(row["input_tokens"] for row in rows) * input_price
            + sum(row["output_tokens"] for row in rows) * output_price
        ) / 1_000_000
        dataset_cost = cost / total * DATASET_SIZE
        print(
            f"Coste estimado: {cost:.4f} USD la muestra, "
            f"{dataset_cost:.2f} USD las {DATASET_SIZE} imágenes"
        )

    quality_met = (
        accuracy >= MIN_CLASSIFICATION_ACCURACY
        and valid_rate >= MIN_VALID_JSON_RATE
        and p95 is not None
        and p95 <= MAX_P95_LATENCY_S
    )
    print(f"Objetivos de calidad: {_targets_verdict(quality_met, dataset_cost)}")


def _targets_verdict(quality_met: bool, dataset_cost: float | None) -> str:
    """Veredicto de los cuatro objetivos; sin coste no pueden darse por cumplidos."""
    if not quality_met:
        return "NO CUMPLIDOS"
    if dataset_cost is None:
        return "SIN COMPROBAR: falta el coste"
    if dataset_cost > MAX_DATASET_COST_USD:
        return "NO CUMPLIDOS"
    return "CUMPLIDOS"


def _percentile_95(sorted_values: list[float]) -> float | None:
    """Percentil 95 por rango más cercano: el menor valor que deja debajo el 95 %."""
    if not sorted_values:
        return None
    return sorted_values[math.ceil(0.95 * len(sorted_values)) - 1]


if __name__ == "__main__":
    main()
