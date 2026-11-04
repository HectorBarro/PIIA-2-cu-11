"""Validación del JSON de extracción contra el esquema de su tipo documental."""

import json
from collections.abc import Iterable
from dataclasses import dataclass

from jsonschema import Draft202012Validator, FormatChecker, ValidationError

from procesamiento_documental.cliente import load_extraction_schema


@dataclass(frozen=True)
class ValidationResult:
    """Si la respuesta del modelo es utilizable y qué campos le faltan.

    `data` es `None` si el texto no es JSON o no es un objeto. `missing_fields` se
    calcula siempre que haya `data`, aunque el JSON no cumpla el esquema.
    """

    is_valid: bool
    data: dict | None
    errors: list[str]
    missing_fields: list[str]


def validate_extraction(document_type: str, content: str) -> ValidationResult:
    """Valida el texto de `ModelClient.extract()`; solo informa, no corrige nada.

    Una respuesta mala del modelo nunca lanza una excepción. Un `document_type`
    desconocido sí lanza `ValueError`, porque es un error de programación.
    """
    validator = Draft202012Validator(
        load_extraction_schema(document_type), format_checker=FormatChecker()
    )
    try:
        data = json.loads(content, parse_constant=_reject_constant)
        if not isinstance(data, dict):
            return _unusable("La respuesta no es un objeto JSON.")
        errors = [
            message
            for error in validator.iter_errors(data)
            for message in _error_messages(error)
        ]
        # `required` da un error por clave ausente, y aquí cada uno las nombra todas.
        errors = list(dict.fromkeys(errors))
        return ValidationResult(not errors, data, errors, _missing_fields(data))
    except ValueError as error:
        return _unusable(f"La respuesta no es un JSON válido: {error}")
    except RecursionError:
        # Las salidas degeneradas del modelo pueden repetir niveles sin fin.
        return _unusable("La respuesta tiene demasiados niveles de anidación.")


def _unusable(message: str) -> ValidationResult:
    return ValidationResult(False, None, [message], [])


def _reject_constant(constant: str) -> None:
    """`json.loads` admite `NaN` e `Infinity`, que no son JSON."""
    raise ValueError(f"{constant} no es un valor JSON")


def _error_messages(error: ValidationError) -> list[str]:
    """Mensajes `ruta: motivo`; si falta o sobra una clave, es la ruta de esa clave."""
    path = _format_path(error.absolute_path)
    if error.validator == "required":
        return [
            f"{_child_path(path, key)}: {key!r} is a required property"
            for key in error.validator_value
            if key not in error.instance
        ]
    if error.validator == "additionalProperties":
        return [
            f"{_child_path(path, key)}: additional property is not allowed"
            for key in error.instance
            if key not in error.schema["properties"]
        ]
    return [f"{path}: {error.message}"]


def _missing_fields(value: object, path: str = "") -> list[str]:
    """Rutas con `null` o una lista vacía, en el orden de las claves del JSON."""
    if value is None or value == []:
        return [path]
    if isinstance(value, dict):
        children = value.items()
    elif isinstance(value, list):
        children = enumerate(value)
    else:
        return []
    return [
        field
        for key, child in children
        for field in _missing_fields(child, _child_path(path, key))
    ]


def _format_path(parts: Iterable[str | int]) -> str:
    path = ""
    for part in parts:
        path = _child_path(path, part)
    return path


def _child_path(path: str, key: str | int) -> str:
    if isinstance(key, int):
        return f"{path}[{key}]"
    return f"{path}.{key}" if path else key
