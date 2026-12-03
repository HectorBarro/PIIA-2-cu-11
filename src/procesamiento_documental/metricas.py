"""Comparación con la referencia, resumen de los reportes de métricas y lotes.

Ni la comparación, ni los reportes, ni los lotes de la evaluación ampliada
conservan los valores extraídos o de referencia.
"""

import csv
import math
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

METRICS_FIELDS = [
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
REPORT_PREFIX = "metricas_"
REPORT_DATE_FORMAT = "%Y%m%d-%H%M%S-%f"
_BOOL_FIELDS = ("clasificacion_correcta", "json_valido", "documento_correcto")
_INT_FIELDS = (
    "campos_totales",
    "campos_correctos",
    "campos_ausentes",
    "campos_incorrectos",
)
_FLOAT_FIELDS = ("tiempo_s",)


@dataclass(frozen=True)
class ExtractionMetrics:
    """Conteos de campos evaluables, correctos y ausentes."""

    total: int
    correct: int
    missing: int

    @property
    def complete(self) -> bool:
        """Indica si todos los campos evaluables coinciden."""
        return self.total > 0 and self.correct == self.total


def _normalize(value: object) -> object:
    if isinstance(value, str):
        return " ".join(value.split()).casefold()
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    if isinstance(value, dict):
        return {key: _normalize(item) for key, item in value.items()}
    return value


def _fields(value: dict, prefix: str = "") -> dict[str, object]:
    fields = {}
    for key, item in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict) and item:
            fields.update(_fields(item, path))
        elif item is not None:
            fields[path] = item
    return fields


def compare_extraction(reference: dict, prediction: dict) -> ExtractionMetrics:
    """Compara campos no nulos; las listas se comparan completas y en orden."""
    expected = _fields(reference)
    actual = _fields(prediction)
    correct = 0
    missing = 0
    for field, value in expected.items():
        if field not in actual or actual[field] is None:
            missing += 1
        elif _normalize(value) == _normalize(actual[field]):
            correct += 1
    return ExtractionMetrics(len(expected), correct, missing)


@dataclass(frozen=True)
class MetricsSummary:
    """Cifras agregadas de un reporte de métricas."""

    documents: int
    classified: int
    correct_classifications: int
    extracted: int
    total_fields: int
    correct_fields: int
    missing_fields: int
    incorrect_fields: int
    complete_documents: int
    invalid_json: int
    api_failures: int
    failures_by_kind: dict[str, int]
    mean_seconds: float | None


@dataclass(frozen=True)
class MetricsReport:
    """Un CSV de métricas leído de disco, con la fecha que lleva en su nombre."""

    path: Path
    created_at: datetime
    rows: list[dict]


def summarize_metrics(rows: list[dict]) -> MetricsSummary:
    """Resume las filas de métricas.

    Una fila sin clasificación queda fuera del acierto de clasificación, y una fila
    sin campos evaluables, fuera del acierto de extracción.
    """
    classified = [row for row in rows if row["clasificacion_correcta"] != ""]
    extracted = [
        row for row in rows if row["campos_totales"] != "" and row["campos_totales"] > 0
    ]
    failures = Counter(row["tipo_error"] for row in rows if row["tipo_error"])
    return MetricsSummary(
        documents=len(rows),
        classified=len(classified),
        correct_classifications=sum(
            row["clasificacion_correcta"] for row in classified
        ),
        extracted=len(extracted),
        total_fields=sum(row["campos_totales"] for row in extracted),
        correct_fields=sum(row["campos_correctos"] for row in extracted),
        missing_fields=sum(row["campos_ausentes"] for row in extracted),
        incorrect_fields=sum(row["campos_incorrectos"] for row in extracted),
        complete_documents=sum(row["documento_correcto"] for row in extracted),
        invalid_json=sum(row["json_valido"] is False for row in rows),
        api_failures=sum(bool(row["etapa_error"]) for row in rows),
        failures_by_kind=dict(failures),
        mean_seconds=(
            sum(row["tiempo_s"] for row in rows) / len(rows) if rows else None
        ),
    )


def load_latest_metrics(output_dir: Path) -> MetricsReport | None:
    """Lee el `metricas_*.csv` más reciente según la fecha de su nombre.

    Devuelve `None` si no hay ninguno. Lanza `ValueError` si su cabecera no es
    `METRICS_FIELDS`.
    """
    reports = []
    for path in Path(output_dir).glob(f"{REPORT_PREFIX}*.csv"):
        created_at = _report_date(path)
        if created_at is not None:
            reports.append((created_at, path))
    if not reports:
        return None
    created_at, path = max(reports)
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != METRICS_FIELDS:
            raise ValueError(
                f"{path.name} no tiene las columnas de un reporte de métricas."
            )
        rows = [_parse_row(row) for row in reader]
    return MetricsReport(path=path, created_at=created_at, rows=rows)


def _report_date(path: Path) -> datetime | None:
    try:
        return datetime.strptime(
            path.stem.removeprefix(REPORT_PREFIX), REPORT_DATE_FORMAT
        )
    except ValueError:
        return None


def _parse_row(row: dict[str, str]) -> dict:
    """Devuelve a cada celda el tipo con que se escribió; vacía sigue siendo `""`."""
    parsed: dict = dict(row)
    for field in _BOOL_FIELDS:
        if row[field] != "":
            parsed[field] = row[field] == "True"
    for field in _INT_FIELDS:
        if row[field] != "":
            parsed[field] = int(row[field])
    for field in _FLOAT_FIELDS:
        if row[field] != "":
            parsed[field] = float(row[field])
    return parsed


# --- Evaluación ampliada: lotes versionados en `resultados/` y su agregado ---

# Objetivos de calidad del modelo. No deciden si se usa: es el único de Groq con
# visión y modo JSON.
MIN_CLASSIFICATION_ACCURACY = 0.95
MIN_VALID_JSON_RATE = 0.90
MAX_P95_LATENCY_S = 10.0
MAX_DATASET_COST_USD = 10.0
DATASET_SIZE = 1000
# Precio de Groq del modelo de `GROQ_MODEL`, en USD por millón de tokens, consultado
# el 03-12-2026. Se usa si no se pasa otro con --precio-entrada / --precio-salida.
DEFAULT_INPUT_PRICE = 0.80
DEFAULT_OUTPUT_PRICE = 4.00

BATCH_META_FIELDS = ["lote", "integrante", "fecha", "modelo", "prompt_version"]
BATCH_MODEL_FIELDS = [
    "classification_latency_s",
    "extraction_latency_s",
    "input_tokens",
    "output_tokens",
    "attempts",
]
# Columnas de un lote y del agregado: sin valores extraídos ni de referencia.
BATCH_FIELDS = BATCH_META_FIELDS + METRICS_FIELDS + BATCH_MODEL_FIELDS
BATCH_PREFIX = "lote_"
_BATCH_INT_FIELDS = ("lote", "integrante", "input_tokens", "output_tokens", "attempts")
_BATCH_FLOAT_FIELDS = ("classification_latency_s", "extraction_latency_s")


@dataclass(frozen=True)
class ModelTestSummary:
    """Cifras de la prueba del modelo: acierto, JSON válidos, latencia y tokens."""

    documents: int
    correct_classifications: int
    valid_json: int
    latencies: int
    mean_latency_s: float | None
    p95_latency_s: float | None
    errors_by_stage: dict[str, int]
    input_tokens: int
    output_tokens: int

    @property
    def accuracy(self) -> float:
        return self.correct_classifications / self.documents if self.documents else 0

    @property
    def valid_rate(self) -> float:
        return self.valid_json / self.documents if self.documents else 0


@dataclass(frozen=True)
class AggregateReport:
    """El CSV agregado de todos los lotes, leído de disco."""

    path: Path
    rows: list[dict]

    @property
    def batches(self) -> list[int]:
        return sorted({row["lote"] for row in self.rows})

    @property
    def members(self) -> list[int]:
        return sorted({row["integrante"] for row in self.rows})

    @property
    def models(self) -> list[str]:
        return sorted({row["modelo"] for row in self.rows})

    @property
    def prompt_versions(self) -> list[str]:
        return sorted({row["prompt_version"] for row in self.rows})


def summarize_model_test(rows: list[dict]) -> ModelTestSummary:
    """Resume filas de la prueba del modelo (columnas de `prueba_modelo_*.csv`).

    La latencia por imagen suma las dos llamadas y solo cuenta las imágenes con
    las dos llamadas correctas.
    """
    latencies = sorted(
        row["classification_latency_s"] + row["extraction_latency_s"]
        for row in rows
        if row["extraction_latency_s"] != ""
    )
    return ModelTestSummary(
        documents=len(rows),
        correct_classifications=sum(
            row["predicted_type"] == row["real_type"] for row in rows
        ),
        valid_json=sum(row["json_valid"] is True for row in rows),
        latencies=len(latencies),
        mean_latency_s=sum(latencies) / len(latencies) if latencies else None,
        p95_latency_s=percentile_95(latencies),
        errors_by_stage=dict(
            Counter(row["error_stage"] for row in rows if row["error_stage"])
        ),
        input_tokens=sum(row["input_tokens"] or 0 for row in rows),
        output_tokens=sum(row["output_tokens"] or 0 for row in rows),
    )


def percentile_95(sorted_values: list[float]) -> float | None:
    """Percentil 95 por rango más cercano: el menor valor que deja debajo el 95 %."""
    if not sorted_values:
        return None
    return sorted_values[math.ceil(0.95 * len(sorted_values)) - 1]


def estimate_dataset_cost(
    summary: ModelTestSummary, input_price: float, output_price: float
) -> tuple[float, float]:
    """Coste en USD de la muestra y extrapolado a las `DATASET_SIZE` imágenes."""
    # Los tokens de las llamadas que Groq rechaza no se conocen: no entran.
    cost = (
        summary.input_tokens * input_price + summary.output_tokens * output_price
    ) / 1_000_000
    return cost, cost / summary.documents * DATASET_SIZE


def quality_verdict(summary: ModelTestSummary, dataset_cost: float | None) -> str:
    """Veredicto de los cuatro objetivos; sin coste no pueden darse por cumplidos."""
    quality_met = (
        summary.accuracy >= MIN_CLASSIFICATION_ACCURACY
        and summary.valid_rate >= MIN_VALID_JSON_RATE
        and summary.p95_latency_s is not None
        and summary.p95_latency_s <= MAX_P95_LATENCY_S
    )
    if not quality_met:
        return "NO CUMPLIDOS"
    if dataset_cost is None:
        return "SIN COMPROBAR: falta el coste"
    if dataset_cost > MAX_DATASET_COST_USD:
        return "NO CUMPLIDOS"
    return "CUMPLIDOS"


def metrics_summary_lines(summary: MetricsSummary) -> list[str]:
    """Texto del resumen de métricas frente a la referencia."""
    lines = [
        "Clasificaciones correctas: "
        f"{summary.correct_classifications}/{summary.classified}",
        f"Campos correctos: {summary.correct_fields}/{summary.total_fields}",
        f"Campos ausentes: {summary.missing_fields}; "
        f"incorrectos: {summary.incorrect_fields}",
        f"Documentos completos: {summary.complete_documents}/{summary.extracted}",
        f"JSON inválidos: {summary.invalid_json}; "
        f"fallos de API: {summary.api_failures}",
        f"Fallos por tipo: {summary.failures_by_kind}",
    ]
    if summary.mean_seconds is not None:
        lines.append(f"Tiempo medio por documento: {summary.mean_seconds:.2f} s")
    return lines


def model_test_summary_lines(
    summary: ModelTestSummary,
    model: str,
    prompt_version: str,
    input_price: float | None,
    output_price: float | None,
) -> list[str]:
    """Texto del resumen de la prueba del modelo, con el veredicto al final."""
    lines = [
        f"Modelo: {model} · PROMPT_VERSION {prompt_version}",
        "Acierto en clasificación: "
        f"{summary.correct_classifications}/{summary.documents} "
        f"({summary.accuracy:.1%})",
        f"JSON válidos: {summary.valid_json}/{summary.documents} "
        f"({summary.valid_rate:.1%})",
    ]
    if summary.latencies:
        lines.append(
            f"Latencia por imagen ({summary.latencies} con las dos llamadas "
            f"correctas): media {summary.mean_latency_s:.2f} s, "
            f"p95 {summary.p95_latency_s:.2f} s"
        )
    else:
        lines.append("Latencia por imagen: sin imágenes con las dos llamadas correctas")
    stages = ", ".join(
        f"{stage}: {count}" for stage, count in sorted(summary.errors_by_stage.items())
    )
    lines.append(f"Errores por etapa: {stages or 'ninguno'}")
    dataset_cost = None
    if input_price is None or output_price is None:
        lines.append(
            "Coste estimado: sin calcular (pasa --precio-entrada y --precio-salida)"
        )
    else:
        cost, dataset_cost = estimate_dataset_cost(summary, input_price, output_price)
        lines.append(
            f"Coste estimado: {cost:.4f} USD la muestra, "
            f"{dataset_cost:.2f} USD las {DATASET_SIZE} imágenes"
        )
    lines.append(f"Objetivos de calidad: {quality_verdict(summary, dataset_cost)}")
    return lines


def batch_row(
    metrics: dict,
    model_test: dict,
    *,
    batch: int,
    member: int,
    date: str,
    model: str,
    prompt_version: str,
) -> dict:
    """Fila de un lote a partir de las dos filas de `evaluate_document()`."""
    row = {
        "lote": batch,
        "integrante": member,
        "fecha": date,
        "modelo": model,
        "prompt_version": prompt_version,
    }
    row.update((field, metrics[field]) for field in METRICS_FIELDS)
    row.update((field, model_test[field]) for field in BATCH_MODEL_FIELDS)
    return row


def model_test_view(row: dict) -> dict:
    """Una fila de lote con las columnas que espera `summarize_model_test()`."""
    return {
        "real_type": row["tipo_real"],
        "predicted_type": row["tipo_predicho"],
        "json_valid": row["json_valido"] is True,
        "error_stage": row["etapa_error"],
        "classification_latency_s": row["classification_latency_s"],
        "extraction_latency_s": row["extraction_latency_s"],
        "input_tokens": row["input_tokens"],
        "output_tokens": row["output_tokens"],
    }


def write_batch(path: Path, rows: list[dict]) -> None:
    """Escribe un lote o el agregado con las columnas `BATCH_FIELDS`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=BATCH_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def load_batch(path: Path) -> list[dict]:
    """Lee un lote o el agregado con los tipos con que se escribió.

    Lanza `ValueError` si su cabecera no es `BATCH_FIELDS`.
    """
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != BATCH_FIELDS:
            raise ValueError(
                f"{Path(path).name} no tiene las columnas de un lote de evaluación."
            )
        return [_parse_batch_row(row) for row in reader]


def merge_batches(batch_dir: Path) -> list[dict]:
    """Junta todos los `lote_*.csv` de `batch_dir`, ordenados por lote y documento.

    Lanza `ValueError` si un documento aparece en dos lotes o si los lotes se
    midieron con más de un modelo o `PROMPT_VERSION`: no serían comparables.
    """
    rows = []
    seen: dict[str, int] = {}
    for path in sorted(Path(batch_dir).glob(f"{BATCH_PREFIX}*.csv")):
        for row in load_batch(path):
            document = row["documento"]
            if document in seen:
                raise ValueError(
                    f"{document} aparece en los lotes {seen[document]} y {row['lote']}."
                )
            seen[document] = row["lote"]
            rows.append(row)
    setups = sorted({(row["modelo"], row["prompt_version"]) for row in rows})
    if len(setups) > 1:
        found = "; ".join(f"{model} con PROMPT_VERSION {v}" for model, v in setups)
        raise ValueError(f"Los lotes no son comparables: se midieron con {found}.")
    return sorted(rows, key=lambda row: (row["lote"], row["documento"]))


def load_aggregate(path: Path) -> AggregateReport | None:
    """Lee el CSV agregado. Devuelve `None` si no existe.

    Lanza `ValueError` si su cabecera no es `BATCH_FIELDS`.
    """
    path = Path(path)
    if not path.is_file():
        return None
    return AggregateReport(path=path, rows=load_batch(path))


def _parse_batch_row(row: dict[str, str]) -> dict:
    parsed = _parse_row(row)
    for field in _BATCH_INT_FIELDS:
        if row[field] != "":
            parsed[field] = int(row[field])
    for field in _BATCH_FLOAT_FIELDS:
        if row[field] != "":
            parsed[field] = float(row[field])
    return parsed
