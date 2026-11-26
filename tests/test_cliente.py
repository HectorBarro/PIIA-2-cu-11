"""Pruebas del cliente con respuestas simuladas de Groq, sin llamar a la API."""

import httpx
import pytest
from conftest import _client, _completion

from procesamiento_documental import cliente
from procesamiento_documental.cliente import (
    ModelClient,
    ModelError,
    load_extraction_schema,
    parse_classification,
)
from procesamiento_documental.perfiles import DocumentProfile, ProfileField
from procesamiento_documental.prompts import DOCUMENT_TYPE_BILL, DOCUMENT_TYPES

IMAGE_URL = "data:image/jpeg;base64,AAAA"


def _error(status_code, headers=None):
    return httpx.Response(
        status_code, headers=headers, json={"error": {"message": "simulated"}}
    )


@pytest.fixture
def sleeps(monkeypatch):
    """Registra las esperas en lugar de dormir."""
    waits = []
    monkeypatch.setattr(cliente.time, "sleep", waits.append)
    return waits


def test_classify_returns_type_and_call_data(sleeps):
    requests = []
    client = _client([_completion('{"document_type": "bill"}')], requests)

    document_type, response = client.classify(IMAGE_URL)

    assert document_type == DOCUMENT_TYPE_BILL
    assert (response.input_tokens, response.output_tokens) == (100, 7)
    assert response.attempts == 1
    assert response.latency_s >= 0
    assert requests[0]["model"] == "test-model"
    assert requests[0]["response_format"] == {"type": "json_object"}
    assert sleeps == []


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_extract_shows_structure_of_document_type(document_type):
    requests = []
    client = _client([_completion('{"hospital": null}')], requests)

    response = client.extract(document_type, IMAGE_URL)

    assert response.content == '{"hospital": null}'
    assert requests[0]["response_format"] == {"type": "json_object"}
    system_prompt = requests[0]["messages"][0]["content"]
    for key in load_extraction_schema(document_type)["properties"]:
        assert f'"{key}":' in system_prompt


def test_extract_with_profile_sends_ocr_and_schema_generated_from_fields():
    requests = []
    content = (
        '{"data":{"account":{"owner":"Alex"}},"evidence":{"account.owner":["p1-b1"]}}'
    )
    client = _client([_completion(content)], requests)
    profile = DocumentProfile(
        id="account-document",
        name="Documento de cuenta",
        description="",
        fields=(ProfileField(path="account.owner", required=True),),
    )

    response = client.extract_with_profile(
        profile,
        [{"block_id": "p1-b1", "page": 1, "text": "Account holder: Alex"}],
    )

    assert response.content == content
    request = requests[0]
    assert '"account":' in request["messages"][0]["content"]
    assert '"Account holder: Alex"' in request["messages"][1]["content"]
    assert '"p1-b1"' in request["messages"][1]["content"]


def test_answer_question_sends_only_json_context():
    requests = []
    client = _client(
        [
            _completion(
                '{"status":"answered","answer":"Hospital Central",'
                '"evidence":[{"source":"entities","field":"hospital"}]}'
            )
        ],
        requests,
    )
    context = {"entities": {"hospital": "Hospital Central"}}

    response = client.answer_question(context, "Which hospital?")

    assert response.content.startswith('{"status":"answered"')
    request = requests[0]
    assert "Hospital Central" in request["messages"][1]["content"]
    assert isinstance(request["messages"][1]["content"], str)
    assert "image_url" not in request["messages"][1]["content"]
    assert request["response_format"] == {"type": "json_object"}


def test_extract_additional_field_sends_image_and_field_name():
    requests = []
    client = _client([_completion('{"found":true,"value":"Room 10"}')], requests)

    response = client.extract_additional_field("bill", IMAGE_URL, "room number")

    assert response.content == '{"found":true,"value":"Room 10"}'
    request = requests[0]
    image_message = request["messages"][1]["content"]
    assert image_message[1]["image_url"]["url"] == IMAGE_URL
    assert '"room number"' in image_message[0]["text"]
    assert request["response_format"] == {"type": "json_object"}


def test_all_calls_send_temperature_zero():
    requests = []
    client = _client(
        [_completion('{"document_type": "bill"}'), _completion('{"hospital": null}')],
        requests,
    )

    client.classify(IMAGE_URL)
    client.extract(DOCUMENT_TYPE_BILL, IMAGE_URL)

    assert [request["temperature"] for request in requests] == [0, 0]


def test_rate_limit_waits_retry_after_and_retries(sleeps):
    requests = []
    responses = [
        _error(429, {"retry-after": "3"}),
        _completion('{"document_type": "discharge_summary"}'),
    ]
    client = _client(responses, requests)

    document_type, response = client.classify(IMAGE_URL)

    assert document_type == "discharge_summary"
    assert response.attempts == 2
    assert sleeps == [3.0]
    assert len(requests) == 2


def test_server_error_retries_with_backoff_until_giving_up(sleeps):
    requests = []
    client = _client([_error(500)] * 3, requests, max_attempts=3)

    with pytest.raises(ModelError, match="3 intento"):
        client.classify(IMAGE_URL)

    assert sleeps == [2.0, 4.0]
    assert len(requests) == 3


def test_rate_limit_with_long_retry_after_fails_without_waiting(sleeps):
    requests = []
    client = _client([_error(429, {"retry-after": "3600"})], requests)

    with pytest.raises(ModelError):
        client.classify(IMAGE_URL)

    assert sleeps == []
    assert len(requests) == 1


def test_bad_request_is_not_retried(sleeps):
    requests = []
    client = _client([_error(400)], requests)

    with pytest.raises(ModelError, match="Error de la API"):
        client.classify(IMAGE_URL)

    assert len(requests) == 1


def test_api_error_keeps_status_and_groq_error_code(sleeps):
    rejection = httpx.Response(
        400,
        json={"error": {"message": "simulated", "code": "json_validate_failed"}},
    )
    client = _client([rejection], [])

    with pytest.raises(ModelError) as raised:
        client.classify(IMAGE_URL)

    assert (raised.value.status_code, raised.value.error_code) == (
        400,
        "json_validate_failed",
    )


def test_missing_model_keeps_status_and_groq_error_code(sleeps):
    not_found = httpx.Response(
        404,
        json={"error": {"message": "simulated", "code": "model_not_found"}},
    )
    client = _client([not_found], [])

    with pytest.raises(ModelError) as raised:
        client.classify(IMAGE_URL)

    assert (raised.value.status_code, raised.value.error_code) == (
        404,
        "model_not_found",
    )


def test_rate_limit_error_keeps_its_status(sleeps):
    client = _client([_error(429, {"retry-after": "3600"})], [])

    with pytest.raises(ModelError) as raised:
        client.classify(IMAGE_URL)

    assert (raised.value.kind, raised.value.status_code) == ("cuota", 429)
    assert raised.value.error_code is None


def test_connection_error_is_retried(sleeps):
    attempts = []

    def handler(request):
        attempts.append(request)
        if len(attempts) == 1:
            raise httpx.ConnectError("simulated")
        return _completion('{"document_type": "bill"}')

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = ModelClient("test-key", "test-model", http_client=http_client)

    _, response = client.classify(IMAGE_URL)

    assert response.attempts == 2
    assert sleeps == [2.0]


def _rejection(failed_generation):
    """400 `json_validate_failed` de Groq con el texto que rechazó."""
    return httpx.Response(
        400,
        json={
            "error": {
                "message": "Failed to generate JSON.",
                "type": "invalid_request_error",
                "code": "json_validate_failed",
                "failed_generation": failed_generation,
            }
        },
    )


def test_answer_that_breaks_schema_is_sent_back_with_its_errors(sleeps):
    requests = []
    responses = [
        _completion('{"document_type": "invoice"}', prompt_tokens=100),
        _completion('{"document_type": "bill"}', prompt_tokens=150),
    ]
    client = _client(responses, requests, max_format_attempts=3)

    document_type, response = client.classify(IMAGE_URL)

    assert document_type == DOCUMENT_TYPE_BILL
    assert response.attempts == 2
    assert (response.input_tokens, response.output_tokens) == (250, 14)
    retry_messages = requests[1]["messages"]
    assert retry_messages[:2] == requests[0]["messages"]
    assert retry_messages[2] == {
        "role": "assistant",
        "content": '{"document_type": "invoice"}',
    }
    assert retry_messages[3]["role"] == "user"
    assert "$.document_type: 'invoice' is not one of" in retry_messages[3]["content"]
    assert sleeps == []


def test_answer_rejected_by_groq_is_retried_with_its_text(sleeps):
    requests = []
    responses = [
        _rejection('{"hospital_depart_'),
        _completion('{"document_type": "bill"}'),
    ]
    client = _client(responses, requests, max_format_attempts=3)

    document_type, response = client.classify(IMAGE_URL)

    assert document_type == DOCUMENT_TYPE_BILL
    assert response.attempts == 2
    assert requests[1]["messages"][2]["content"] == '{"hospital_depart_'
    assert "not valid JSON" in requests[1]["messages"][3]["content"]


def test_last_answer_is_returned_when_it_still_breaks_schema():
    requests = []
    client = _client(
        [_completion('{"hospital": null}')] * 3, requests, max_format_attempts=3
    )

    response = client.extract(DOCUMENT_TYPE_BILL, IMAGE_URL)

    assert response.content == '{"hospital": null}'
    assert response.attempts == 3
    assert len(requests) == 3


def test_repeated_rejection_raises_with_last_failed_generation():
    requests = []
    responses = [_rejection("{"), _rejection('{"a":')]
    client = _client(responses, requests, max_format_attempts=2)

    with pytest.raises(ModelError, match="json_validate_failed") as raised:
        client.extract(DOCUMENT_TYPE_BILL, IMAGE_URL)

    assert raised.value.failed_generation == '{"a":'
    assert raised.value.attempts == 2
    assert len(requests) == 2


@pytest.mark.parametrize(
    "content", ["not json", "[]", '{"document_type": "invoice"}', "{}"]
)
def test_parse_classification_rejects_invalid_responses(content):
    with pytest.raises(ModelError):
        parse_classification(content)


def test_from_env_requires_both_variables(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    with pytest.raises(RuntimeError, match="GROQ_MODEL"):
        ModelClient.from_env()

    monkeypatch.setenv("GROQ_MODEL", "test-model")
    assert ModelClient.from_env().model == "test-model"
