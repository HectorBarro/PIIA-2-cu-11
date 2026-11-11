"""Prueba del modelo de `GROQ_MODEL` con 40 imágenes (specs/prueba-modelo-groq.md).

Desde la raíz del repositorio, con los precios de Groq en USD por millón de tokens:
    python script/prueba_modelo.py --precio-entrada <USD/M> --precio-salida <USD/M>

Procesa 20 facturas y 20 informes de alta, guarda una fila por imagen en
`output/prueba_modelo_<AAAAMMDD-HHMM>.csv` e imprime el resumen y el veredicto.
"""

import argparse
import csv
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from procesamiento_documental.cliente import ModelClient
from procesamiento_documental.ingesta import (
    Document,
    image_to_data_url,
    load_dataset,
    sample_documents,
)
from procesamiento_documental.pipeline import DocumentResult, process_document
from procesamiento_documental.prompts import PROMPT_VERSION

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "output"

PER_TYPE = 20
SEED = 42
DATASET_SIZE = 1000

# Umbrales para dar el modelo por confirmado.
MIN_CLASSIFICATION_ACCURACY = 0.95
MIN_VALID_JSON_RATE = 0.90
MAX_P95_LATENCY_S = 10.0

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


def main() -> None:
    args = _parse_args()
    load_dotenv(PROJECT_ROOT / ".env")
    try:
        client = ModelClient.from_env()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error

    sample = sample_documents(load_dataset(), per_type=PER_TYPE, seed=SEED)
    csv_path = OUTPUT_DIR / f"prueba_modelo_{datetime.now():%Y%m%d-%H%M}.csv"
    rows = []
    with csv_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=COLUMNS)
        writer.writeheader()
        for position, document in enumerate(sample, start=1):
            row = _process(client, document)
            writer.writerow(row)
            csv_file.flush()
            rows.append(row)
            status = row["error_stage"] or ("ok" if row["json_valid"] else "no válido")
            print(f"[{position}/{len(sample)}] {document.filename}: {status}")

    _print_summary(rows, client.model, args.precio_entrada, args.precio_salida)
    print(f"\nResultados: {csv_path.relative_to(PROJECT_ROOT)}")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--precio-entrada",
        type=float,
        required=True,
        help="USD por millón de tokens de entrada",
    )
    parser.add_argument(
        "--precio-salida",
        type=float,
        required=True,
        help="USD por millón de tokens de salida",
    )
    return parser.parse_args()


def _process(client: ModelClient, document: Document) -> dict:
    """Procesa una imagen; un fallo se anota en su fila y no detiene el script."""
    row = dict.fromkeys(COLUMNS, "")
    row.update(
        filename=document.filename,
        real_type=document.document_type,
        json_valid=False,
        input_tokens=0,
        output_tokens=0,
        attempts=0,
    )
    try:
        image_data_url = image_to_data_url(document.image_path.read_bytes())
        result = process_document(client, image_data_url)
    except Exception as error:  # cualquier fallo: se sigue con la siguiente imagen
        row.update(error_stage="script", error=f"{type(error).__name__}: {error}")
        return row
    row.update(_result_columns(result))
    return row


def _result_columns(result: DocumentResult) -> dict:
    responses = [r for r in (result.classification, result.extraction) if r]
    columns = {
        "predicted_type": result.document_type or "",
        "error_stage": result.error_stage or "",
        "error": result.error or "",
        "input_tokens": sum(r.input_tokens for r in responses),
        "output_tokens": sum(r.output_tokens for r in responses),
        "attempts": result.attempts,
        "extraction_raw": result.failed_generation or "",
    }
    if result.classification:
        columns["classification_latency_s"] = round(result.classification.latency_s, 3)
    if result.extraction:
        columns["extraction_latency_s"] = round(result.extraction.latency_s, 3)
        columns["extraction_raw"] = result.extraction.content
    if result.validation:
        columns["json_valid"] = result.validation.is_valid
        columns["missing_fields"] = ";".join(result.validation.missing_fields)
    return columns


def _print_summary(
    rows: list[dict], model: str, input_price: float, output_price: float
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
    # Los tokens de las llamadas que Groq rechaza no se conocen: no entran en el coste.
    cost = (
        sum(row["input_tokens"] for row in rows) * input_price
        + sum(row["output_tokens"] for row in rows) * output_price
    ) / 1_000_000

    accuracy = correct / total
    valid_rate = valid / total
    p95 = _percentile_95(latencies)

    print(f"\nModelo: {model} · PROMPT_VERSION {PROMPT_VERSION}")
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
    print(
        f"Coste estimado: {cost:.4f} USD la muestra, "
        f"{cost / total * DATASET_SIZE:.2f} USD las {DATASET_SIZE} imágenes"
    )

    confirmed = (
        accuracy >= MIN_CLASSIFICATION_ACCURACY
        and valid_rate >= MIN_VALID_JSON_RATE
        and p95 is not None
        and p95 <= MAX_P95_LATENCY_S
    )
    print(f"Veredicto: modelo {'CONFIRMADO' if confirmed else 'DESCARTADO'}")


def _percentile_95(sorted_values: list[float]) -> float | None:
    """Percentil 95 por rango más cercano: el menor valor que deja debajo el 95 %."""
    if not sorted_values:
        return None
    return sorted_values[math.ceil(0.95 * len(sorted_values)) - 1]


if __name__ == "__main__":
    main()
