"""Comparación con la referencia depurada y resumen de los reportes de métricas.

Ni la comparación ni los reportes conservan los valores extraídos o de referencia.
"""

import csv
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
