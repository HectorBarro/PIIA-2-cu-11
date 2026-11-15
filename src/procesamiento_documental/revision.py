"""Cambios entre el JSON que extrajo el modelo y el que ha validado una persona."""

from typing import TypedDict


class EntityChange(TypedDict):
    """Un campo cuyo valor validado no es el que extrajo el modelo.

    `field` es la ruta del campo, con la notación de `missing_fields`.
    """

    field: str
    original: object
    validated: object


def entity_changes(original: dict, validated: dict) -> list[EntityChange]:
    """Lista los campos de `validated` que no valen lo mismo que en `original`.

    Solo baja de nivel cuando el valor es un objeto en los dos JSON: las listas
    se comparan enteras, porque añadir o borrar un elemento desplaza los demás.
    La comparación es exacta, salvo que `null`, una lista vacía, un texto en
    blanco y una clave ausente cuentan como el mismo valor, «sin dato».
    """
    return _changes(original, validated, "")


def _changes(original: object, validated: object, path: str) -> list[EntityChange]:
    if isinstance(original, dict) and isinstance(validated, dict):
        # Primero las claves del JSON validado; después, las que solo tiene el otro.
        return [
            change
            for key in dict.fromkeys([*validated, *original])
            for change in _changes(
                original.get(key), validated.get(key), f"{path}.{key}" if path else key
            )
        ]
    if _without_empty_forms(original) == _without_empty_forms(validated):
        return []
    return [{"field": path, "original": original, "validated": validated}]


def _without_empty_forms(value: object) -> object:
    """El valor con todas las formas de «sin dato» reducidas a `None`."""
    if isinstance(value, dict):
        items = {key: _without_empty_forms(item) for key, item in value.items()}
        return {key: item for key, item in items.items() if item is not None}
    if isinstance(value, list):
        return [_without_empty_forms(item) for item in value] or None
    if isinstance(value, str) and not value.strip():
        return None
    return value
