"""Conversión entre el JSON de extracción y las tablas que muestra la interfaz."""

import json
import math
import re
from typing import Final

import pandas as pd

from procesamiento_documental.cliente import load_extraction_schema
from procesamiento_documental.validacion import ValidationResult, validate_extraction

TABLE_FIELDS: Final = "campos"
TABLE_PROCEDURES: Final = "procedimientos"
TABLE_MEDICATIONS: Final = "medicamentos"

FIELD_COLUMNS: Final = ["campo", "valor"]
MEDICATION_COLUMN: Final = "medicamento"

# Claves del JSON que son listas y tienen tabla propia.
_PROCEDURES_KEY: Final = "procedures"
_MEDICATIONS_KEY: Final = "medications"

_INTEGER: Final = re.compile(r"[+-]?[0-9]+")
_DECIMAL: Final = re.compile(r"[+-]?([0-9]+\.[0-9]*|\.?[0-9]+)([eE][+-]?[0-9]+)?")
# Por encima de este valor un `float` ya no representa todos los enteros.
_MAX_EXACT_INTEGER: Final = 2**53


def entities_to_tables(document_type: str, data: dict) -> dict[str, pd.DataFrame]:
    """Reparte el JSON de extracción en las tablas de su tipo documental.

    Devuelve siempre `campos` y `procedimientos`, y además `medicamentos` si el
    esquema del tipo tiene `medications`. Las columnas de `procedimientos` son las
    claves que el esquema da a cada procedimiento. `data` puede no cumplir el
    esquema: lo que no encaja en una lista se queda fuera de su tabla, y la
    validación es la que informa de ello.
    """
    properties = load_extraction_schema(document_type)["properties"]
    procedure_schemas = properties[_PROCEDURES_KEY]["items"]["properties"]
    procedures = [
        procedure
        for procedure in _as_list(data.get(_PROCEDURES_KEY))
        if isinstance(procedure, dict)
    ]

    tables = {
        TABLE_FIELDS: pd.DataFrame(_field_rows(data), columns=FIELD_COLUMNS),
        TABLE_PROCEDURES: pd.DataFrame(
            {
                column: _column(
                    [procedure.get(column) for procedure in procedures], schema
                )
                for column, schema in procedure_schemas.items()
            }
        ),
    }
    if _MEDICATIONS_KEY in properties:
        tables[TABLE_MEDICATIONS] = pd.DataFrame(
            {
                MEDICATION_COLUMN: _column(
                    _as_list(data.get(_MEDICATIONS_KEY)),
                    properties[_MEDICATIONS_KEY]["items"],
                )
            }
        )
    return tables


def tables_to_entities(document_type: str, tables: dict[str, pd.DataFrame]) -> dict:
    """Reconstruye el JSON de extracción desde sus tablas, quizá ya editadas.

    Es la inversa de `entities_to_tables()`. Cada celda vuelve con el tipo que
    el esquema da a su campo: una celda vacía es `null` y un número escrito como
    texto es un número. Los campos de texto, como los códigos `cpt` o `npi`, no
    se convierten nunca, así que conservan los ceros a la izquierda. Una tabla de
    lista sin filas vuelve como `null`, no como `[]`. Lo que no se puede
    convertir se deja como está: lo señala la validación, no esta función.
    """
    properties = load_extraction_schema(document_type)["properties"]
    fields = tables[TABLE_FIELDS]

    data: dict = {}
    for field, value in zip(
        fields["campo"].tolist(), fields["valor"].tolist(), strict=True
    ):
        path = str(field).split(".")
        _set_field(data, path, _cell_value(value, _field_schema(properties, path)))

    procedure_schemas = properties[_PROCEDURES_KEY]["items"]["properties"]
    data[_PROCEDURES_KEY] = [
        {
            column: _cell_value(value, procedure_schemas.get(column, {}))
            for column, value in row.items()
        }
        for row in tables[TABLE_PROCEDURES].to_dict("records")
    ] or None
    if _MEDICATIONS_KEY in properties:
        medication_schema = properties[_MEDICATIONS_KEY]["items"]
        data[_MEDICATIONS_KEY] = [
            _cell_value(value, medication_schema)
            for value in tables[TABLE_MEDICATIONS][MEDICATION_COLUMN].tolist()
        ] or None

    # Las claves salen en el orden del esquema; las que no son suyas, al final.
    return {key: data[key] for key in properties if key in data} | data


def validate_tables(
    document_type: str, tables: dict[str, pd.DataFrame]
) -> ValidationResult:
    """Valida contra el esquema el JSON que forman las tablas.

    Usa `validate_extraction()`, la misma validación que la respuesta del modelo.
    El `data` del resultado es el JSON reconstruido.
    """
    entities = tables_to_entities(document_type, tables)
    return validate_extraction(
        document_type, json.dumps(entities, ensure_ascii=False, default=str)
    )


def _field_rows(value: dict, path: str = "") -> list[dict[str, str]]:
    """Una fila por valor, con la notación de ruta de `missing_fields`.

    Los campos `null` tienen fila con el valor vacío, para poder rellenarlos.
    """
    rows = []
    for key, item in value.items():
        if not path and key in (_PROCEDURES_KEY, _MEDICATIONS_KEY):
            continue
        field = f"{path}.{key}" if path else key
        if isinstance(item, dict) and item:
            rows.extend(_field_rows(item, field))
        else:
            rows.append({"campo": field, "valor": _display_value(item)})
    return rows


def _column(values: list, schema: dict) -> pd.Series:
    """Columna de una tabla de lista, con el tipo que el esquema da a su campo.

    El tipo no depende de los valores: así una columna sin datos, o una tabla
    sin filas, sigue siendo de números o de texto y se puede editar. Una columna
    numérica con algún valor que no es un número pasa a ser de texto, para que
    ese valor se vea y se pueda corregir.
    """
    if _is_number_schema(schema) and all(
        value is None or _is_number(value) for value in values
    ):
        return pd.Series(values, dtype="float64")
    return pd.Series(
        [None if value is None else _display_value(value) for value in values],
        dtype="string",
    )


def _display_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _field_schema(properties: dict, path: list[str]) -> dict:
    """Esquema del campo de esa ruta; vacío si el esquema no lo tiene."""
    schema: object = {"properties": properties}
    for key in path:
        children = schema.get("properties") if isinstance(schema, dict) else None
        schema = children.get(key) if isinstance(children, dict) else None
    return schema if isinstance(schema, dict) else {}


def _set_field(data: dict, path: list[str], value: object) -> None:
    *parents, leaf = path
    for key in parents:
        child = data.get(key)
        if not isinstance(child, dict):
            child = data[key] = {}
        data = child
    data[leaf] = value


def _cell_value(value: object, schema: dict) -> object:
    """Valor JSON de una celda, según el esquema de su campo."""
    if _is_empty(value):
        return None
    if not _is_number_schema(schema):
        return value
    if isinstance(value, str):
        number = _parse_number(value)
        return value if number is None else number
    if _is_number(value):
        # Un infinito no es JSON: va como texto para que la validación lo nombre.
        return _plain_number(value) if math.isfinite(value) else str(value)
    return value


def _is_empty(value: object) -> bool:
    """Una celda sin dato: `None`, el nulo de pandas o texto en blanco."""
    if isinstance(value, str):
        return not value.strip()
    return (
        value is None
        or value is pd.NA
        or (isinstance(value, float) and math.isnan(value))
    )


def _is_number_schema(schema: dict) -> bool:
    types = schema.get("type", [])
    types = [types] if isinstance(types, str) else types
    return "number" in types or "integer" in types


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _parse_number(text: str) -> int | float | None:
    """El número que hay escrito en `text`, o `None` si no es un número finito."""
    text = text.strip()
    if _INTEGER.fullmatch(text):
        return int(text)
    if _DECIMAL.fullmatch(text):
        number = float(text)
        return _plain_number(number) if math.isfinite(number) else None
    return None


def _plain_number(number: float) -> int | float:
    """Los decimales sin parte fraccionaria vuelven como enteros: `80`, no `80.0`."""
    if (
        isinstance(number, float)
        and number.is_integer()
        and abs(number) < _MAX_EXACT_INTEGER
    ):
        return int(number)
    return number
