"""Conversión del JSON de extracción a las tablas que muestra la interfaz."""

import json
from typing import Final

import pandas as pd

from procesamiento_documental.cliente import load_extraction_schema

TABLE_FIELDS: Final = "campos"
TABLE_PROCEDURES: Final = "procedimientos"
TABLE_MEDICATIONS: Final = "medicamentos"

FIELD_COLUMNS: Final = ["campo", "valor"]
MEDICATION_COLUMN: Final = "medicamento"

# Claves del JSON que son listas y tienen tabla propia.
_PROCEDURES_KEY: Final = "procedures"
_MEDICATIONS_KEY: Final = "medications"


def entities_to_tables(document_type: str, data: dict) -> dict[str, pd.DataFrame]:
    """Reparte el JSON de extracción en las tablas de su tipo documental.

    Devuelve siempre `campos` y `procedimientos`, y además `medicamentos` si el
    esquema del tipo tiene `medications`. Las columnas de `procedimientos` son las
    claves que el esquema da a cada procedimiento. `data` puede no cumplir el
    esquema: lo que no encaja en una lista se queda fuera de su tabla, y la
    validación es la que informa de ello.
    """
    properties = load_extraction_schema(document_type)["properties"]
    procedure_columns = list(properties[_PROCEDURES_KEY]["items"]["properties"])

    tables = {
        TABLE_FIELDS: pd.DataFrame(_field_rows(data), columns=FIELD_COLUMNS),
        TABLE_PROCEDURES: pd.DataFrame(
            [
                {column: procedure.get(column) for column in procedure_columns}
                for procedure in _as_list(data.get(_PROCEDURES_KEY))
                if isinstance(procedure, dict)
            ],
            columns=procedure_columns,
        ),
    }
    if _MEDICATIONS_KEY in properties:
        tables[TABLE_MEDICATIONS] = pd.DataFrame(
            {MEDICATION_COLUMN: _as_list(data.get(_MEDICATIONS_KEY))},
            columns=[MEDICATION_COLUMN],
        )
    return tables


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


def _display_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []
