"""Perfiles documentales reutilizables y esquemas JSON generados desde ellos."""

import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final, Literal

PROFILE_DIR: Final = Path(__file__).resolve().parents[2] / "data" / "profiles"
_SCHEMA_DIR: Final = Path(__file__).resolve().parents[1]
_BUILTIN_SCHEMAS: Final = {
    "bill": (_SCHEMA_DIR / "Hospital_Bill.json", "Factura médica"),
    "discharge_summary": (
        _SCHEMA_DIR / "Discharge_Summary.json",
        "Informe de alta hospitalaria",
    ),
}
_FIELD_PATH: Final = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_-]*(?:\[\])?(?:\.[A-Za-z_][A-Za-z0-9_-]*(?:\[\])?)*$"
)
_SEGMENT: Final = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*)(\[\])?$")
FieldType = Literal["string", "number", "integer", "boolean", "date"]


class ProfileError(ValueError):
    """Un perfil documental no es válido o no se puede guardar."""


@dataclass(frozen=True)
class ProfileField:
    """Un campo seleccionable del perfil, con ruta, tipo y reglas."""

    path: str
    type: FieldType = "string"
    required: bool = False
    description: str = ""


@dataclass(frozen=True)
class DocumentProfile:
    """Definición reutilizable de los datos que se extraen de un documento."""

    id: str
    name: str
    description: str
    fields: tuple[ProfileField, ...]

    def to_dict(self) -> dict[str, object]:
        """Representación serializable y editable del perfil."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "fields": [asdict(field) for field in self.fields],
        }

    @classmethod
    def from_dict(cls, value: object) -> "DocumentProfile":
        """Valida y lee un perfil serializado."""
        if not isinstance(value, dict):
            raise ProfileError("El perfil debe ser un objeto JSON.")
        profile_id = value.get("id")
        name = value.get("name")
        description = value.get("description", "")
        raw_fields = value.get("fields")
        if (
            not isinstance(profile_id, str)
            or not _is_slug(profile_id)
            or not isinstance(name, str)
            or not name.strip()
            or not isinstance(description, str)
            or not isinstance(raw_fields, list)
            or not raw_fields
        ):
            raise ProfileError("El perfil debe tener id, nombre y campos válidos.")

        fields = []
        seen_paths = set()
        for raw_field in raw_fields:
            if not isinstance(raw_field, dict):
                raise ProfileError("Cada campo del perfil debe ser un objeto.")
            path = raw_field.get("path")
            field_type = raw_field.get("type", "string")
            required = raw_field.get("required", False)
            field_description = raw_field.get("description", "")
            if (
                not isinstance(path, str)
                or not _FIELD_PATH.fullmatch(path)
                or not isinstance(field_type, str)
                or field_type not in {"string", "number", "integer", "boolean", "date"}
                or not isinstance(required, bool)
                or not isinstance(field_description, str)
            ):
                raise ProfileError(f"El campo {path!r} no tiene una definición válida.")
            if path in seen_paths:
                raise ProfileError(f"El campo {path!r} está duplicado.")
            seen_paths.add(path)
            fields.append(
                ProfileField(
                    path=path,
                    type=field_type,
                    required=required,
                    description=field_description,
                )
            )

        profile = cls(
            id=profile_id,
            name=name.strip(),
            description=description.strip(),
            fields=tuple(fields),
        )
        profile_schema(profile)
        return profile


@dataclass
class _FieldNode:
    """Árbol intermedio para crear objetos y listas desde rutas de perfil."""

    children: dict[str, "_FieldNode"]
    field_type: FieldType | None = None
    required: bool = False
    is_array: bool = False
    description: str = ""

    @classmethod
    def create(cls) -> "_FieldNode":
        return cls(children={})


class ProfileStore:
    """Perfiles incorporados y perfiles personalizados guardados localmente."""

    def __init__(self, directory: Path = PROFILE_DIR) -> None:
        self.directory = Path(directory)

    def list_profiles(self) -> list[DocumentProfile]:
        """Perfiles médicos iniciales más los guardados por la persona."""
        profiles = {profile.id: profile for profile in _builtin_profiles()}
        if not self.directory.exists():
            return list(profiles.values())
        for path in sorted(self.directory.glob("*.json")):
            profile = self._read(path)
            if path.stem != profile.id:
                raise ProfileError(
                    f"El fichero {path.name!r} debe llamarse {profile.id!r}.json."
                )
            profiles[profile.id] = profile
        return list(profiles.values())

    def get(self, profile_id: str) -> DocumentProfile:
        """Busca un perfil local o uno de los perfiles iniciales."""
        local_path = self.directory / f"{profile_id}.json"
        if local_path.is_file():
            profile = self._read(local_path)
            if profile.id != profile_id:
                raise ProfileError("El id del perfil no coincide con su fichero.")
            return profile
        for profile in _builtin_profiles():
            if profile.id == profile_id:
                return profile
        raise ProfileError(f"No existe el perfil {profile_id!r}.")

    def save(self, profile: DocumentProfile) -> Path:
        """Guarda explícitamente un perfil en disco, reemplazando su versión local."""
        validated = DocumentProfile.from_dict(profile.to_dict())
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / f"{validated.id}.json"
        temporary_path = path.with_suffix(".json.tmp")
        try:
            temporary_path.write_text(
                json.dumps(validated.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(path)
        except OSError as error:
            raise ProfileError(f"No se pudo guardar el perfil: {error}") from error
        return path

    @staticmethod
    def _read(path: Path) -> DocumentProfile:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ProfileError(
                f"No se pudo leer el perfil {path.name!r}: {error}"
            ) from error
        return DocumentProfile.from_dict(value)


def profile_schema(profile: DocumentProfile) -> dict[str, object]:
    """Genera un JSON Schema Draft 2020-12 para un perfil editable."""
    root = _FieldNode.create()
    seen_paths = set()
    for field in profile.fields:
        if not _FIELD_PATH.fullmatch(field.path):
            raise ProfileError(f"La ruta {field.path!r} no es válida.")
        if field.path in seen_paths:
            raise ProfileError(f"El campo {field.path!r} está duplicado.")
        if not isinstance(field.type, str) or field.type not in {
            "string",
            "number",
            "integer",
            "boolean",
            "date",
        }:
            raise ProfileError(f"El tipo del campo {field.path!r} no es válido.")
        seen_paths.add(field.path)
        node = root
        for raw_segment in field.path.split("."):
            match = _SEGMENT.fullmatch(raw_segment)
            if match is None:
                raise ProfileError(f"La ruta {field.path!r} no es válida.")
            key, array_marker = match.groups()
            node = node.children.setdefault(key, _FieldNode.create())
            node.is_array = node.is_array or array_marker is not None
        if node.children:
            raise ProfileError(
                f"La ruta {field.path!r} entra en conflicto con un grupo de campos."
            )
        node.field_type = field.type
        node.required = field.required
        node.description = field.description

    _validate_field_tree(root)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{profile.id}.schema.json",
        "title": profile.name,
        "description": profile.description,
        **_object_schema(root),
    }


def propose_profile_id(name: str) -> str:
    """Convierte un nombre legible en un id de perfil estable."""
    normalized = unicodedata.normalize("NFKD", name)
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii").lower()
    profile_id = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    return profile_id if profile_id and profile_id[0].isalpha() else "documento"


def _builtin_profiles() -> list[DocumentProfile]:
    profiles = []
    for profile_id, (schema_path, name) in _BUILTIN_SCHEMAS.items():
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ProfileError(
                f"No se pudo cargar el perfil inicial {profile_id!r}: {error}"
            ) from error
        profiles.append(
            DocumentProfile(
                id=profile_id,
                name=name,
                description=schema.get("description", ""),
                fields=tuple(_fields_from_schema(schema)),
            )
        )
    return profiles


def _fields_from_schema(
    schema: dict[str, object], path: str = ""
) -> list[ProfileField]:
    fields = []
    properties = schema.get("properties", {})
    required_properties = schema.get("required", [])
    if isinstance(properties, dict):
        for key, child in properties.items():
            if not isinstance(child, dict):
                continue
            child_path = f"{path}.{key}" if path else key
            required = key in required_properties
            child_types = child.get("type", [])
            child_types = [child_types] if isinstance(child_types, str) else child_types
            if "object" in child_types or "properties" in child:
                fields.extend(_fields_from_schema(child, child_path))
            elif "array" in child_types:
                items = child.get("items", {})
                if isinstance(items, dict) and (
                    "properties" in items or items.get("type") == "object"
                ):
                    fields.extend(_fields_from_schema(items, f"{child_path}[]"))
                else:
                    item_type = _field_type(items if isinstance(items, dict) else {})
                    fields.append(
                        ProfileField(
                            path=f"{child_path}[]",
                            type=item_type,
                            required=required,
                            description=str(child.get("description", "")),
                        )
                    )
            else:
                fields.append(
                    ProfileField(
                        path=child_path,
                        type=_field_type(child),
                        required=required,
                        description=str(child.get("description", "")),
                    )
                )
    return fields


def _field_type(schema: dict[str, object]) -> FieldType:
    if schema.get("format") == "date":
        return "date"
    types = schema.get("type", [])
    types = [types] if isinstance(types, str) else types
    if "string" in types:
        return "string"
    if "number" in types:
        return "number"
    if "integer" in types:
        return "integer"
    if "boolean" in types:
        return "boolean"
    return "string"


def _object_schema(node: _FieldNode) -> dict[str, object]:
    properties = {key: _node_schema(child) for key, child in node.children.items()}
    required = [
        key
        for key, child in node.children.items()
        if child.required or _contains_required(child)
    ]
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": required,
    }


def _node_schema(node: _FieldNode) -> dict[str, object]:
    if node.children:
        schema = _object_schema(node)
        if node.is_array:
            schema = {"type": ["array", "null"], "items": schema}
    elif node.is_array:
        item = _scalar_schema(node.field_type or "string")
        item_type = item["type"]
        schema = {
            "type": ["array", "null"],
            "items": {
                "type": item_type
                if isinstance(item_type, list)
                else [item_type, "null"]
            },
        }
    else:
        schema = _scalar_schema(node.field_type or "string")
    if node.description:
        schema["description"] = node.description
    return schema


def _scalar_schema(field_type: FieldType) -> dict[str, object]:
    if field_type == "date":
        return {"type": ["string", "null"], "format": "date"}
    return {"type": [field_type, "null"]}


def _contains_required(node: _FieldNode) -> bool:
    return any(
        child.required or _contains_required(child) for child in node.children.values()
    )


def _validate_field_tree(node: _FieldNode, path: str = "") -> None:
    if node.children and node.field_type is not None:
        raise ProfileError(f"El campo {path!r} no puede ser también un grupo.")
    for key, child in node.children.items():
        _validate_field_tree(child, f"{path}.{key}" if path else key)


def _is_slug(value: str) -> bool:
    return bool(re.fullmatch(r"[a-z][a-z0-9-]*", value))
