"""Comparación de resultados con la referencia depurada, sin conservar valores."""

from dataclasses import dataclass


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
