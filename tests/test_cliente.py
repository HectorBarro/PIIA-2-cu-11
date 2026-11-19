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
    assert requests[0]["response_format"]["json_schema"]["name"] == (
        "document_classification"
    )
    assert sleeps == []


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_extract_sends_schema_of_document_type(document_type):
    requests = []
    client = _client([_completion('{"hospital": null}')], requests)

    response = client.extract(document_type, IMAGE_URL)

    assert response.content == '{"hospital": null}'
    sent_format = requests[0]["response_format"]["json_schema"]
    assert sent_format["schema"] == load_extraction_schema(document_type)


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
    assert request["response_format"]["json_schema"]["name"] == "document_question"


def test_extract_additional_field_sends_image_and_field_name():
    requests = []
    client = _client([_completion('{"found":true,"value":"Room 10"}')], requests)

    response = client.extract_additional_field("bill", IMAGE_URL, "room number")

    assert response.content == '{"found":true,"value":"Room 10"}'
    request = requests[0]
    image_message = request["messages"][1]["content"]
    assert image_message[1]["image_url"]["url"] == IMAGE_URL
    assert '"room number"' in image_message[0]["text"]
    assert (
        request["response_format"]["json_schema"]["name"]
        == "additional_field_extraction"
    )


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
