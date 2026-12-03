"""Prueba el modelo de `GROQ_MODEL` y evalúa sus métricas en una sola ejecución.

Desde la raíz del repositorio:
    python script/evaluar_metricas.py [--per-type N]
        [--integrante {1,2,3} --dia N]
        [--precio-entrada <USD/M>] [--precio-salida <USD/M>]

Procesa 12 facturas y 12 informes de alta (semilla 42; `--per-type` cambia el número
de cada tipo) llamando a Groq una sola vez por documento, y con ese mismo resultado
escribe dos CSV en `output/`:

- `prueba_modelo_<AAAAMMDD-HHMM>.csv`: clasificación, validez del JSON, latencia,
  tokens y coste, para comprobar si el modelo cumple los objetivos de calidad.
- `metricas_<AAAAMMDD-HHMMSS-ffffff>.csv`: conteos de campos frente a la verdad de
  referencia, sin guardar los valores.

Con `--integrante` y `--dia` (evaluación ampliada) procesa el lote que les toca
(día 1: lotes 1 a 3; día 2: 4 a 6...), 10 documentos de cada tipo que no comparte
ningún otro lote, y además lo guarda en `resultados/evaluacion/lote_<NN>.csv`,
que se sube al repositorio. Si ese fichero ya existe, solo procesa los documentos
que faltan o que fallaron por la API (un 429, por ejemplo).
`script/agregar_evaluacion.py` junta todos los lotes.

Al terminar imprime el resumen de las métricas, el de la prueba y si se cumplen
los objetivos. El coste se calcula con el precio de Groq en USD por millón de
tokens: por defecto, `DEFAULT_INPUT_PRICE` y `DEFAULT_OUTPUT_PRICE` de
`metricas.py`; `--precio-entrada` y `--precio-salida` lo cambian.
"""

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from procesamiento_documental.cliente import ModelClient
from procesamiento_documental.ingesta import (
    Document,
    batch_documents,
    batch_number,
    image_to_data_url,
    load_dataset,
    sample_documents,
)
from procesamiento_documental.metricas import (
    BATCH_PREFIX,
    DEFAULT_INPUT_PRICE,
    DEFAULT_OUTPUT_PRICE,
    METRICS_FIELDS,
    batch_row,
    compare_extraction,
    load_batch,
    metrics_summary_lines,
    model_test_summary_lines,
    model_test_view,
    summarize_metrics,
    summarize_model_test,
    write_batch,
)
from procesamiento_documental.pipeline import DocumentResult, process_document
from procesamiento_documental.prompts import PROMPT_VERSION

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "output"
BATCH_DIR = PROJECT_ROOT / "resultados" / "evaluacion"

PER_TYPE = 12
# Documentos de cada tipo de un lote de la evaluación ampliada: 20 por lote, para
# que quepa con holgura en la cuota diaria de una clave.
BATCH_PER_TYPE = 10
SEED = 42
MEMBERS = 3
STAGE_SCRIPT = "script"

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

    dataset = load_dataset()
    batch = None
    if args.integrante is None:
        sample = sample_documents(
            dataset, per_type=args.per_type or PER_TYPE, seed=SEED
        )
    else:
        batch = batch_number(args.integrante, args.dia, MEMBERS)
        try:
            sample = batch_documents(
                dataset, batch, BATCH_PER_TYPE, seed=SEED, take=args.per_type
            )
        except ValueError as error:
            raise SystemExit(str(error)) from error
        batch_path = BATCH_DIR / f"{BATCH_PREFIX}{batch:02d}.csv"
        done = _finished_rows(batch_path, client.model)
        print(
            f"Integrante {args.integrante}, día {args.dia}: lote {batch} "
            f"({len(done)} documentos ya hechos)"
        )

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
            if batch is not None and document.filename in done:
                print(f"[{position}/{len(sample)}] {document.filename}: ya hecho")
                continue
            rows = evaluate_document(client, document)
            metrics_writer.writerow(rows.metrics)
            model_test_writer.writerow(rows.model_test)
            metrics_file.flush()
            model_test_file.flush()
            metrics_rows.append(rows.metrics)
            model_test_rows.append(rows.model_test)
            if batch is not None:
                done[document.filename] = batch_row(
                    rows.metrics,
                    rows.model_test,
                    batch=batch,
                    member=args.integrante,
                    date=f"{datetime.now():%Y-%m-%d}",
                    model=client.model,
                    prompt_version=PROMPT_VERSION,
                )
                # Se reescribe tras cada documento: un corte no pierde lo hecho.
                write_batch(batch_path, _in_sample_order(sample, done))
            status = rows.model_test["error_stage"] or (
                "ok" if rows.model_test["json_valid"] else "no válido"
            )
            print(f"[{position}/{len(sample)}] {document.filename}: {status}")

    if batch is not None:
        # El resumen es el del lote completo, incluidas las filas de otros días.
        metrics_rows = _in_sample_order(sample, done)
        model_test_rows = [model_test_view(row) for row in metrics_rows]
    print("\n== Métricas frente a la referencia ==")
    _print_metrics_summary(metrics_rows)
    print("\n== Prueba del modelo ==")
    _print_model_test_summary(
        model_test_rows, client.model, args.precio_entrada, args.precio_salida
    )
    print(f"\nResultados: {metrics_path.relative_to(PROJECT_ROOT)}")
    print(f"            {model_test_path.relative_to(PROJECT_ROOT)}")
    if batch is not None:
        print(f"            {batch_path.relative_to(PROJECT_ROOT)} (súbelo al repo)")


def _finished_rows(batch_path: Path, model: str) -> dict[str, dict]:
    """Filas ya hechas de un lote, por documento; las que fallaron se repiten.

    Termina el script si el lote se midió con otro modelo u otra `PROMPT_VERSION`.
    """
    if not batch_path.is_file():
        return {}
    try:
        rows = load_batch(batch_path)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    for row in rows:
        if (row["modelo"], row["prompt_version"]) != (model, PROMPT_VERSION):
            raise SystemExit(
                f"{batch_path.name} se midió con {row['modelo']} y PROMPT_VERSION "
                f"{row['prompt_version']}, no con {model} y {PROMPT_VERSION}. "
                "No se mezclan mediciones distintas."
            )
    return {row["documento"]: row for row in rows if not row["etapa_error"]}


def _in_sample_order(sample: list[Document], rows: dict[str, dict]) -> list[dict]:
    return [rows[doc.filename] for doc in sample if doc.filename in rows]


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--per-type",
        type=_positive_int,
        help=(
            f"documentos de cada tipo (por defecto, {PER_TYPE}; en un lote, "
            f"{BATCH_PER_TYPE} como máximo)"
        ),
    )
    parser.add_argument(
        "--integrante",
        type=int,
        choices=range(1, MEMBERS + 1),
        help="quién ejecuta la evaluación ampliada (1, 2 o 3; con --dia)",
    )
    parser.add_argument(
        "--dia",
        type=_positive_int,
        help="día de la evaluación ampliada, desde 1 (con --integrante)",
    )
    parser.add_argument(
        "--precio-entrada",
        type=float,
        default=DEFAULT_INPUT_PRICE,
        help=(
            f"USD por millón de tokens de entrada (por defecto, {DEFAULT_INPUT_PRICE})"
        ),
    )
    parser.add_argument(
        "--precio-salida",
        type=float,
        default=DEFAULT_OUTPUT_PRICE,
        help=(
            f"USD por millón de tokens de salida (por defecto, {DEFAULT_OUTPUT_PRICE})"
        ),
    )
    args = parser.parse_args(argv)
    if (args.integrante is None) != (args.dia is None):
        parser.error("--integrante y --dia van juntos")
    if (
        args.integrante is not None
        and args.per_type is not None
        and args.per_type > BATCH_PER_TYPE
    ):
        parser.error(f"en un lote, --per-type no puede pasar de {BATCH_PER_TYPE}")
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
    for line in metrics_summary_lines(summarize_metrics(rows)):
        print(line)


def _print_model_test_summary(
    rows: list[dict],
    model: str,
    input_price: float | None,
    output_price: float | None,
) -> None:
    summary = summarize_model_test(rows)
    for line in model_test_summary_lines(
        summary, model, PROMPT_VERSION, input_price, output_price
    ):
        print(line)


if __name__ == "__main__":
    main()
