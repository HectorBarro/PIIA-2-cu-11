"""Junta los lotes de la evaluación ampliada en un solo CSV y resume sus métricas.

Desde la raíz del repositorio, después de `git pull`:
    python script/agregar_evaluacion.py
        [--precio-entrada <USD/M>] [--precio-salida <USD/M>]

Lee `resultados/evaluacion/lote_*.csv`, que deja `script/evaluar_metricas.py` con
`--integrante` y `--dia`, y escribe `resultados/evaluacion_agregada.csv`, el que
muestra la app en la pestaña «Reporte de métricas». No llama a Groq. Termina con
un error si un documento aparece en dos lotes o si los lotes se midieron con
modelos o `PROMPT_VERSION` distintos. El coste usa por defecto el precio de
`DEFAULT_INPUT_PRICE` y `DEFAULT_OUTPUT_PRICE` de `metricas.py`.
"""

import argparse
from pathlib import Path

from procesamiento_documental.metricas import (
    DEFAULT_INPUT_PRICE,
    DEFAULT_OUTPUT_PRICE,
    AggregateReport,
    merge_batches,
    metrics_summary_lines,
    model_test_summary_lines,
    model_test_view,
    summarize_metrics,
    summarize_model_test,
    write_batch,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BATCH_DIR = PROJECT_ROOT / "resultados" / "evaluacion"
AGGREGATE_PATH = PROJECT_ROOT / "resultados" / "evaluacion_agregada.csv"


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    try:
        rows = merge_batches(BATCH_DIR)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    if not rows:
        raise SystemExit(
            f"No hay lotes en {BATCH_DIR.relative_to(PROJECT_ROOT)}. Ejecuta antes "
            "python script/evaluar_metricas.py --integrante N --dia N"
        )
    write_batch(AGGREGATE_PATH, rows)
    report = AggregateReport(path=AGGREGATE_PATH, rows=rows)

    print(
        f"{len(rows)} documentos de {len(report.batches)} lotes "
        f"({', '.join(map(str, report.batches))}) "
        f"y {len(report.members)} integrantes"
    )
    print("\n== Métricas frente a la referencia ==")
    for line in metrics_summary_lines(summarize_metrics(rows)):
        print(line)
    print("\n== Prueba del modelo ==")
    [model] = report.models
    [prompt_version] = report.prompt_versions
    summary = summarize_model_test([model_test_view(row) for row in rows])
    for line in model_test_summary_lines(
        summary, model, prompt_version, args.precio_entrada, args.precio_salida
    ):
        print(line)
    print(f"\nAgregado: {AGGREGATE_PATH.relative_to(PROJECT_ROOT)} (súbelo al repo)")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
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
    return args


if __name__ == "__main__":
    main()
