"""Ficheros de exportación del resultado de un documento, generados en memoria."""

import csv
import io
import json
from pathlib import PurePath

import pandas as pd

from procesamiento_documental.tablas import FIELD_COLUMNS, entities_to_tables


def export_file_name(source_file: str, extension: str) -> str:
    """Nombre del fichero exportado: `<imagen>_entidades.<extension>`.

    `<imagen>` es el nombre del documento sin su extensión.
    """
    return f"{PurePath(source_file).stem}_entidades.{extension}"


def to_json_bytes(
    source_file: str, document_type: str, entities: dict, validated_by_human: bool
) -> bytes:
    """JSON con el documento de origen, su tipo, la marca de revisión y `entities`.

    `entities` va tal cual lo define el esquema, con sus `null`.
    """
    export = {
        "source_file": source_file,
        "document_type": document_type,
        "validated_by_human": validated_by_human,
        "entities": entities,
    }
    return json.dumps(export, ensure_ascii=False, indent=2).encode("utf-8")


def to_csv_bytes(entities: dict) -> bytes:
    """CSV con las columnas `campo` y `valor` y una fila por valor del JSON.

    Las rutas usan la notación de `missing_fields`: `patient.name`,
    `procedures[0].cpt`, `medications[1]`. Un `null` es una celda vacía. Va en
    UTF-8 con BOM, como el CSV del reporte, para que Excel lea bien los acentos.
    """
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(FIELD_COLUMNS)
    writer.writerows(_value_rows(entities))
    return buffer.getvalue().encode("utf-8-sig")


def to_excel_bytes(document_type: str, entities: dict) -> bytes:
    """Excel con una hoja por tabla de resultados del tipo documental.

    Las hojas son las tablas de `entities_to_tables()`: `campos`,
    `procedimientos` y, en los informes de alta, `medicamentos`.
    """
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, table in entities_to_tables(document_type, entities).items():
            table.to_excel(writer, sheet_name=name, index=False)
            for row in writer.sheets[name].iter_rows():
                for cell in row:
                    # Un texto que empieza por `=` es un dato del documento, no
                    # una fórmula: Excel no debe ejecutarlo.
                    if cell.data_type == "f":
                        cell.data_type = "s"
    return buffer.getvalue()


def _value_rows(value: object, path: str = "") -> list[tuple[str, str]]:
    """Una fila `(ruta, valor)` por cada valor que no es un objeto ni una lista."""
    if isinstance(value, dict) and value:
        return [
            row
            for key, child in value.items()
            for row in _value_rows(child, f"{path}.{key}" if path else key)
        ]
    if isinstance(value, list) and value:
        return [
            row
            for index, child in enumerate(value)
            for row in _value_rows(child, f"{path}[{index}]")
        ]
    return [(path, _cell_text(value))]


def _cell_text(value: object) -> str:
    if value is None or value == [] or value == {}:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)
