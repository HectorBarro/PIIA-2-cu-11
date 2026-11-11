"""Evalúa 40 documentos con las referencias depuradas y guarda conteos por imagen."""

import csv
from collections import Counter
from datetime import datetime
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from procesamiento_documental.cliente import ModelClient
from procesamiento_documental.ingesta import (
    Document,
    image_to_data_url,
    load_evaluation_dataset,
    sample_documents,
)
from procesamiento_documental.metricas import compare_extraction
from procesamiento_documental.pipeline import process_document

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "output"
FIELDS = [
    "documento",
    "tipo_real",
    "tipo_predicho",
    "clasificacion_correcta",
    "json_valido",
    "campos_totales",
    "campos_correctos",
    "campos_ausentes",
    "campos_incorrectos",
    "documento_correcto",
    "etapa_error",
    "tipo_error",
    "tiempo_s",
]


def evaluate_document(client: ModelClient, document: Document) -> dict:
    """Procesa un documento y devuelve solo indicadores, sin datos extraídos."""
    image = image_to_data_url(document.image_path.read_bytes())
    started_at = perf_counter()
    result = process_document(client, image)
    elapsed = perf_counter() - started_at
    row = dict.fromkeys(FIELDS, "")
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


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env")
    try:
        client = ModelClient.from_env()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
    sample = sample_documents(load_evaluation_dataset(), per_type=20, seed=42)
    OUTPUT_DIR.mkdir(exist_ok=True)
    path = OUTPUT_DIR / f"metricas_{datetime.now():%Y%m%d-%H%M%S-%f}.csv"
    rows = []
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for document in sample:
            row = evaluate_document(client, document)
            writer.writerow(row)
            stream.flush()
            rows.append(row)
            print(f"{len(rows)}/{len(sample)}: {document.filename}")

    classified = [row for row in rows if row["clasificacion_correcta"] != ""]
    extracted = [
        row for row in rows if row["campos_totales"] != "" and row["campos_totales"] > 0
    ]
    fields = sum(row["campos_totales"] for row in extracted)
    correct = sum(row["campos_correctos"] for row in extracted)
    complete = sum(row["documento_correcto"] for row in extracted)
    invalid = sum(row["json_valido"] is False for row in rows)
    failures = sum(bool(row["etapa_error"]) for row in rows)
    missing = sum(row["campos_ausentes"] for row in extracted)
    incorrect = sum(row["campos_incorrectos"] for row in extracted)
    error_types = Counter(row["tipo_error"] for row in rows if row["tipo_error"])
    correct_classifications = sum(row["clasificacion_correcta"] for row in classified)
    print(f"Clasificaciones correctas: {correct_classifications}/{len(classified)}")
    print(f"Campos correctos: {correct}/{fields}")
    print(f"Campos ausentes: {missing}; incorrectos: {incorrect}")
    print(f"Documentos completos: {complete}/{len(extracted)}")
    print(f"JSON inválidos: {invalid}; fallos de API: {failures}")
    print(f"Fallos por tipo: {dict(error_types)}")
    mean_time = sum(row["tiempo_s"] for row in rows) / len(rows)
    print(f"Tiempo medio por documento: {mean_time:.2f} s")
    print(f"Resultados: {path}")


if __name__ == "__main__":
    main()
