"""Pruebas de perfiles reutilizables y esquemas JSON generados."""

import json

import pytest
from jsonschema import Draft202012Validator

from procesamiento_documental.perfiles import (
    DocumentProfile,
    ProfileError,
    ProfileField,
    ProfileStore,
    profile_schema,
    propose_profile_id,
)


def test_builtin_profiles_are_loaded_from_existing_document_schemas(tmp_path):
    profiles = ProfileStore(tmp_path).list_profiles()

    assert [profile.id for profile in profiles] == ["bill", "discharge_summary"]
    for profile in profiles:
        Draft202012Validator.check_schema(profile_schema(profile))
    bill = next(profile for profile in profiles if profile.id == "bill")
    assert any(field.path == "patient.mrn" for field in bill.fields)
    assert any(field.path == "procedures[].desc" for field in bill.fields)


def test_profile_schema_supports_nested_and_repeated_fields():
    profile = DocumentProfile(
        id="bank-statement",
        name="Extracto bancario",
        description="Datos de la cuenta y sus movimientos.",
        fields=(
            ProfileField("titular", required=True),
            ProfileField("periodo.inicio", "date", required=True),
            ProfileField("periodo.fin", "date"),
            ProfileField("movimientos[].fecha", "date", required=True),
            ProfileField("movimientos[].concepto", required=True),
            ProfileField("movimientos[].importe", "number", required=True),
            ProfileField("movimientos[].saldo", "number"),
        ),
    )
    schema = profile_schema(profile)

    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=None)
    assert validator.is_valid(
        {
            "titular": "Ana",
            "periodo": {"inicio": "2026-01-01", "fin": None},
            "movimientos": [
                {
                    "fecha": "2026-01-02",
                    "concepto": "Compra",
                    "importe": -12.5,
                    "saldo": 87.5,
                }
            ],
        }
    )
    assert not validator.is_valid(
        {
            "titular": "Ana",
            "periodo": {"inicio": "2026-01-01", "fin": None},
            "movimientos": [{"fecha": "2026-01-02", "concepto": "Compra"}],
        }
    )


def test_profile_store_saves_custom_profiles_and_overrides_builtins(tmp_path):
    store = ProfileStore(tmp_path)
    profile = DocumentProfile(
        id="bill",
        name="Factura personalizada",
        description="Campos ajustados por el equipo.",
        fields=(ProfileField("invoice_number", required=True),),
    )

    saved_path = store.save(profile)

    assert saved_path == tmp_path / "bill.json"
    assert json.loads(saved_path.read_text(encoding="utf-8"))["name"] == profile.name
    assert store.get("bill") == profile
    assert len(store.list_profiles()) == 2


@pytest.mark.parametrize(
    "fields",
    [
        (ProfileField("items.name"), ProfileField("items", "string")),
        (ProfileField("transactions[].date"), ProfileField("transactions[].date")),
    ],
)
def test_profile_schema_rejects_conflicting_or_duplicate_paths(fields):
    profile = DocumentProfile("invalid", "Inválido", "", fields)

    with pytest.raises(ProfileError):
        profile_schema(profile)


def test_profile_from_dict_rejects_invalid_paths_and_ids():
    with pytest.raises(ProfileError, match="id, nombre y campos"):
        DocumentProfile.from_dict({"id": "../escape", "name": "Bad", "fields": []})


def test_profile_from_dict_rejects_non_string_field_types():
    with pytest.raises(ProfileError, match="definición válida"):
        DocumentProfile.from_dict(
            {
                "id": "test-profile",
                "name": "Perfil",
                "fields": [{"path": "name", "type": ["string"]}],
            }
        )


def test_profile_id_is_generated_from_readable_names():
    assert propose_profile_id("Extracto bancario") == "extracto-bancario"
    assert propose_profile_id("账户信息") == "documento"
