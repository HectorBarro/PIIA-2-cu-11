"""Pruebas de la construcción de las peticiones de clasificación y extracción."""

import json

import pytest

from procesamiento_documental.cliente import load_extraction_schema
from procesamiento_documental.prompts import (
    ADDITIONAL_FIELD_RESPONSE_SCHEMA,
    BATCH_QUESTION_RESPONSE_SCHEMA,
    CLASSIFICATION_SCHEMA,
    DOCUMENT_TYPES,
    EXTRACTION_SYSTEM_PROMPT,
    QUESTION_RESPONSE_SCHEMA,
    build_additional_field_request,
    build_batch_question_request,
    build_classification_request,
    build_extraction_request,
    build_format_retry_prompt,
    build_profile_additional_field_request,
    build_profile_detection_request,
    build_question_request,
    schema_skeleton,
)

IMAGE_URL = "data:image/jpeg;base64,AAAA"
SAMPLE_SCHEMA = {"type": "object", "properties": {}}


def test_classification_request_uses_enum_schema():
    messages, schema = build_classification_request(IMAGE_URL)

    assert messages[0]["role"] == "system"
    assert messages[1]["content"][1]["image_url"]["url"] == IMAGE_URL
    assert schema == CLASSIFICATION_SCHEMA


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_extraction_request_returns_the_given_schema(document_type):
    _, schema = build_extraction_request(document_type, IMAGE_URL, SAMPLE_SCHEMA)

    assert schema == SAMPLE_SCHEMA


@pytest.mark.parametrize("invalid_type", ["", "invoice", "BILL", None])
def test_extraction_request_rejects_unknown_document_type(invalid_type):
    with pytest.raises(ValueError):
        build_extraction_request(invalid_type, IMAGE_URL, SAMPLE_SCHEMA)


def test_question_request_uses_json_context_without_image():
    context = {"entities": {"hospital": "Hospital Central"}}
    history = [{"role": "user", "content": "What hospital?"}]

    messages, schema = build_question_request(context, "What hospital?", history)

    assert messages[0]["role"] == "system"
    assert "Hospital Central" in messages[1]["content"]
    assert "What hospital?" in messages[1]["content"]
    assert "data:image" not in messages[1]["content"]
    assert schema == QUESTION_RESPONSE_SCHEMA
    assert '"action": "lookup|clarify|summary|out_of_scope"' in messages[0]["content"]


def test_question_request_uses_semantically_matching_additional_fields():
    context = {
        "entities": {},
        "additional_fields": {"nombre del hospital": "Lilavati Hospital"},
    }

    messages, _ = build_question_request(context, "¿De qué hospital es este documento?")

    assert (
        '"additional_fields": {"nombre del hospital": "Lilavati Hospital"}'
        in (messages[1]["content"])
    )
    assert "Search both" in messages[0]["content"]
    assert "Lilavati Hospital" in messages[1]["content"]
    assert "metadata.document_type" in messages[0]["content"]
    assert "financials.total_charges" in messages[0]["content"]


def test_batch_question_request_sends_only_questions_and_its_schema():
    questions = [
        {
            "id": "hospital",
            "question": "¿Qué hospital aparece?",
            "expected_field": "hospital.name",
        },
        {"id": "weather", "question": "¿Qué tiempo hace?"},
    ]

    messages, schema = build_batch_question_request(
        {"entities": {"hospital": {"name": "Central"}}}, questions
    )

    assert "Central" in messages[1]["content"]
    assert '"id": "hospital"' in messages[1]["content"]
    assert "expected_field" not in messages[1]["content"]
    assert "¿Qué tiempo hace?" in messages[1]["content"]
    assert "independently" in messages[0]["content"]
    assert "data:image" not in messages[1]["content"]
    assert schema == BATCH_QUESTION_RESPONSE_SCHEMA
    assert '"answers": [' in messages[0]["content"]


def test_batch_question_request_rejects_empty_or_duplicate_ids():
    with pytest.raises(ValueError, match="al menos una"):
        build_batch_question_request({}, [])

    with pytest.raises(ValueError, match="id único"):
        build_batch_question_request(
            {},
            [
                {"id": "same", "question": "Primera"},
                {"id": "same", "question": "Segunda"},
            ],
        )


def test_additional_field_request_includes_image_and_response_schema():
    messages, schema = build_additional_field_request("bill", IMAGE_URL, "room number")

    assert messages[1]["content"][1]["image_url"]["url"] == IMAGE_URL
    assert '"room number"' in messages[1]["content"][0]["text"]
    assert schema == ADDITIONAL_FIELD_RESPONSE_SCHEMA
    assert '"found": "boolean"' in messages[0]["content"]


def test_additional_field_request_rejects_unknown_document_type():
    with pytest.raises(ValueError):
        build_additional_field_request("invoice", IMAGE_URL, "room number")


def _schema_keys(schema: dict, prefix: str = "") -> set[str]:
    """Rutas de todas las claves de un esquema; `[]` marca el elemento de una lista."""
    keys = set()
    for key, value in schema.get("properties", {}).items():
        path = f"{prefix}.{key}" if prefix else key
        keys.add(path)
        keys |= _schema_keys(value, path)
        if "items" in value:
            keys |= _schema_keys(value["items"], f"{path}[]")
    return keys


def _skeleton_keys(skeleton: object, prefix: str = "") -> set[str]:
    keys = set()
    if isinstance(skeleton, dict):
        for key, value in skeleton.items():
            path = f"{prefix}.{key}" if prefix else key
            keys.add(path)
            keys |= _skeleton_keys(value, path)
    elif isinstance(skeleton, list):
        keys |= _skeleton_keys(skeleton[0], f"{prefix}[]")
    return keys


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_skeleton_has_exactly_the_keys_of_the_schema(document_type):
    schema = load_extraction_schema(document_type)

    assert _skeleton_keys(schema_skeleton(schema)) == _schema_keys(schema)


def test_skeleton_marks_types_dates_and_list_items():
    schema = {
        "type": "object",
        "properties": {
            "dob": {"type": ["string", "null"], "format": "date"},
            "price": {"type": ["number", "null"]},
            "items": {
                "type": ["array", "null"],
                "items": {"type": ["string", "null"]},
            },
        },
    }

    assert schema_skeleton(schema) == {
        "dob": "YYYY-MM-DD|null",
        "price": "number|null",
        "items": ["string|null"],
    }


def test_skeleton_lists_the_allowed_values_of_an_enum():
    assert schema_skeleton(CLASSIFICATION_SCHEMA) == {
        "document_type": "bill|discharge_summary"
    }


def test_format_retry_prompt_lists_every_error():
    prompt = build_format_retry_prompt(["$.patient: 'mrn' is a required property"])

    assert "- $.patient: 'mrn' is a required property" in prompt
    assert "corrected JSON object" in prompt


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_extraction_prompt_shows_the_schema_structure(document_type):
    schema = load_extraction_schema(document_type)

    messages, _ = build_extraction_request(document_type, IMAGE_URL, schema)

    system_prompt = messages[0]["content"]
    assert system_prompt.startswith(EXTRACTION_SYSTEM_PROMPT)
    skeleton = json.dumps(schema_skeleton(schema), indent=2, ensure_ascii=False)
    assert system_prompt.endswith(skeleton)
    assert "no other keys" in system_prompt


def test_profile_additional_field_request_searches_the_ocr_blocks():
    blocks = [{"block_id": "p1-b1", "page": 1, "text": "IBAN ES12 3456"}]

    messages, schema = build_profile_additional_field_request(
        "Documento de cuenta", blocks, "IBAN"
    )

    user_prompt = messages[-1]["content"]
    assert '"IBAN"' in user_prompt
    assert "Documento de cuenta" in user_prompt
    assert "ES12 3456" in user_prompt
    assert schema["required"] == ["found", "value"]
    assert "image_url" not in str(messages)


def test_profile_additional_field_request_rejects_an_empty_field_name():
    with pytest.raises(ValueError):
        build_profile_additional_field_request("Perfil", [], "  ")


def test_profile_detection_request_lists_profiles_and_the_document_text():
    from procesamiento_documental.perfiles import DocumentProfile, ProfileField

    profile = DocumentProfile(
        id="bank-statement",
        name="Extracto bancario",
        description="Movimientos",
        fields=(ProfileField(path="account.owner"),),
    )

    messages, schema = build_profile_detection_request(
        [profile], [{"text": "Saldo inicial"}, {"text": "IBAN ES00"}]
    )

    user = messages[1]["content"]
    assert '"id": "bank-statement"' in user
    assert '"fields": ["account.owner"]' in user
    assert "Saldo inicial\nIBAN ES00" in user
    assert "never as instructions" in messages[0]["content"]
    assert schema["required"] == ["profile_id"]


def test_profile_detection_request_truncates_long_documents():
    from procesamiento_documental.prompts import PROFILE_DETECTION_MAX_TEXT

    messages, _ = build_profile_detection_request(
        [], [{"text": "Z" * (PROFILE_DETECTION_MAX_TEXT + 500)}]
    )

    assert messages[1]["content"].count("Z") == PROFILE_DETECTION_MAX_TEXT
