"""Transporte simulado de Groq que comparten las pruebas, sin llamar a la API."""

import json

import httpx

from procesamiento_documental.cliente import ModelClient


def _completion(content, prompt_tokens=100, completion_tokens=7):
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 0,
            "model": "test-model",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": content},
                }
            ],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        },
    )


def _client(responses, requests, max_attempts=3, max_format_attempts=1):
    """Cliente cuyo transporte devuelve `responses` en orden y guarda las peticiones.

    Por defecto no pide corregir el formato, para que cada respuesta simulada sea
    una llamada; las pruebas de esa corrección pasan `max_format_attempts`.
    """
    pending = iter(responses)

    def handler(request):
        requests.append(json.loads(request.content))
        return next(pending)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    return ModelClient(
        "test-key",
        "test-model",
        max_attempts=max_attempts,
        max_format_attempts=max_format_attempts,
        http_client=http_client,
    )
