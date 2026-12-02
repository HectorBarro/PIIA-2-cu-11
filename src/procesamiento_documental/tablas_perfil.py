"""Conversión entre el JSON de un perfil genérico y las tablas que muestra la interfaz.

Es el equivalente de `tablas.py` para un perfil cualquiera: no sabe qué campos hay
hasta que lee el perfil. Los campos sueltos van a la tabla `campos`; cada lista
(`transactions[].amount`, `tags[]`) tiene su propia tabla, con una columna por campo.
"""

import json
from dataclasses import dataclass, replace
from typing import Final

import pandas as pd

from procesamiento_documental.integraciones import validate_extraction_data
from procesamiento_documental.perfiles import DocumentProfile
from procesamiento_documental.tablas import (
    FIELD_COLUMNS,
    TABLE_FIELDS,
    _is_empty,
    _parse_number,
    _set_field,
)
from procesamiento_documental.validacion import ValidationResult, _missing_fields

LIST_PREFIX: Final = "lista:"
VALUE_COLUMN: Final = "valor"

_JSON: Final = "json"
_TRUE: Final = {"true", "verdadero", "sí", "si", "yes", "1"}
_FALSE: Final = {"false", "falso", "no", "0"}


@dataclass(frozen=True)
class _Column:
    """Una columna de una tabla de lista: dónde va su valor dentro de cada elemento."""

    name: str
    relative: str
    type: str


def profile_to_tables(profile: DocumentProfile, data: dict) -> dict[str, pd.DataFrame]:
    """Reparte el JSON de extracción de un perfil en sus tablas.

    Devuelve siempre `campos` y una tabla `lista:<ruta>` por cada lista del perfil.
    Las columnas salen del perfil y no de los datos, así que una lista vacía sigue
    teniendo sus columnas y se puede rellenar. Una lista dentro de otra va en una
    celda, como JSON.
    """
    scalars, lists = _layout(profile)
    tables = {
        TABLE_FIELDS: pd.DataFrame(
            [
                {"campo": field.path, "valor": _display(_get(data, field.path)) or ""}
                for field in scalars
            ],
            columns=FIELD_COLUMNS,
        )
    }
    for key, columns in lists.items():
        items = _as_list(_get(data, key))
        tables[f"{LIST_PREFIX}{key}"] = pd.DataFrame(
            {
                column.name: pd.Series(
                    [
                        _display(_item_value(item, column))
                        for item in items
                        if column.relative == "" or isinstance(item, dict)
                    ],
                    dtype="string",
                )
                for column in columns
            }
        )
    return tables


def profile_tables_to_entities(
    profile: DocumentProfile, tables: dict[str, pd.DataFrame]
) -> dict:
    """Reconstruye el JSON de un perfil desde sus tablas, quizá ya editadas.

    Es la inversa de `profile_to_tables()`. Una celda vacía es `null`, y un número,
    un booleano o una lista escritos como texto vuelven con su tipo. Los campos de
    texto y las fechas no se convierten nunca. Una fila en blanco no cuenta, y una
    lista sin filas vuelve como `null`. Lo que no se puede convertir se deja como
    está: lo señala la validación, no esta función.
    """
    scalars, lists = _layout(profile)
    types = {field.path: field.type for field in scalars}

    data: dict = {}
    fields = tables[TABLE_FIELDS]
    for field, value in zip(
        fields["campo"].tolist(), fields["valor"].tolist(), strict=True
    ):
        path = str(field)
        _set_field(data, path.split("."), _convert(value, types.get(path, "string")))

    for key, columns in lists.items():
        items = []
        for row in tables[f"{LIST_PREFIX}{key}"].to_dict("records"):
            item = _row_item(row, columns)
            if item is not None:
                items.append(item)
        _set_field(data, key.split("."), items or None)
    return data


def validate_profile_tables(
    profile: DocumentProfile, tables: dict[str, pd.DataFrame]
) -> ValidationResult:
    """Valida contra el esquema del perfil el JSON que forman las tablas.

    El `data` del resultado es el JSON reconstruido.
    """
    entities = profile_tables_to_entities(profile, tables)
    # `default=str` y la vuelta atrás dejan solo tipos JSON, como en la tubería.
    entities = json.loads(json.dumps(entities, ensure_ascii=False, default=str))
    result = validate_extraction_data(profile, entities)
    return replace(result, missing_fields=_missing_fields(entities))


def table_title(name: str) -> str:
    """Título de una tabla de `profile_to_tables()`."""
    if name.startswith(LIST_PREFIX):
        return f"Lista «{name.removeprefix(LIST_PREFIX)}»"
    return "Campos"


def _layout(profile: DocumentProfile) -> tuple[list, dict[str, list[_Column]]]:
    """Campos sueltos del perfil y, por cada lista, las columnas de su tabla."""
    scalars = []
    lists: dict[str, dict[str, _Column]] = {}
    for field in profile.fields:
        segments = field.path.split(".")
        start = next(
            (index for index, part in enumerate(segments) if part.endswith("[]")),
            None,
        )
        if start is None:
            scalars.append(field)
            continue
        key = ".".join([*segments[:start], segments[start].removesuffix("[]")])
        rest = segments[start + 1 :]
        nested = next(
            (index for index, part in enumerate(rest) if part.endswith("[]")), None
        )
        if nested is None:
            relative, column_type = ".".join(rest), field.type
        else:
            # Una lista dentro de otra cabe entera en una celda, como JSON.
            relative = ".".join([*rest[:nested], rest[nested].removesuffix("[]")])
            column_type = _JSON
        column = _Column(relative or VALUE_COLUMN, relative, column_type)
        lists.setdefault(key, {}).setdefault(column.name, column)
    return scalars, {key: list(columns.values()) for key, columns in lists.items()}


def _get(data: object, path: str) -> object:
    """El valor de esa ruta con puntos, o `None` si no hay camino hasta él."""
    for key in path.split("."):
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def _item_value(item: object, column: _Column) -> object:
    return item if column.relative == "" else _get(item, column.relative)


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _display(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _row_item(row: dict, columns: list[_Column]) -> object | None:
    """El elemento de lista que forma una fila, o `None` si está en blanco."""
    if len(columns) == 1 and columns[0].relative == "":
        return _convert(row.get(VALUE_COLUMN), columns[0].type)
    item: dict = {}
    has_value = False
    for column in columns:
        value = _convert(row.get(column.name), column.type)
        has_value = has_value or value is not None
        _set_field(item, column.relative.split("."), value)
    return item if has_value else None


def _convert(value: object, field_type: str) -> object:
    """Valor JSON de una celda, según el tipo de su campo."""
    if _is_empty(value):
        return None
    if not isinstance(value, str):
        return value
    if field_type == _JSON:
        try:
            return json.loads(value)
        except ValueError:
            return value
    if field_type in {"number", "integer"}:
        number = _parse_number(value)
        return value if number is None else number
    if field_type == "boolean":
        lowered = value.strip().lower()
        if lowered in _TRUE:
            return True
        if lowered in _FALSE:
            return False
    return value
