"""Mensajes de error para quien usa la app: qué ha pasado y qué puede hacer.

Traducen los fallos de Groq, que llegan en inglés y con detalles técnicos, a un
texto en castellano. El texto original se conserva aparte como detalle técnico.
"""

from dataclasses import dataclass

from procesamiento_documental.pipeline import STAGE_CLASSIFICATION, STAGE_EXTRACTION

# Lo que la app intentaba hacer en cada etapa, para completar «No se ha podido…».
_STAGE_ACTIONS = {
    STAGE_CLASSIFICATION: "identificar el tipo de documento",
    STAGE_EXTRACTION: "extraer los datos del documento",
}
_RETRY = "Pulsa «Procesar documento» para intentarlo de nuevo."
_REPORT = (
    "Si el problema continúa, avisa al equipo técnico y comparte con él el "
    "detalle técnico del error."
)


@dataclass(frozen=True)
class UserMessage:
    """Mensaje de error para la interfaz.

    `problem` explica qué ha pasado y `action`, qué puede hacer la persona.
    """

    problem: str
    action: str


# La imagen no se ha podido preparar para enviarla: no es un JPEG ni un PNG.
IMAGE_ERROR_MESSAGE = UserMessage(
    "No se ha podido procesar el documento porque el fichero no es una imagen "
    "JPEG válida.",
    "Sube el documento como imagen JPEG y vuelve a pulsar «Procesar documento».",
)


def model_error_message(
    stage: str | None,
    kind: str | None = None,
    status_code: int | None = None,
    error_code: str | None = None,
) -> UserMessage:
    """Mensaje para un fallo del modelo en `stage`, con los datos de `ModelError`.

    `kind`, `status_code` y `error_code` son los atributos de `ModelError`; si
    faltan todos, el mensaje es genérico.
    """
    failed = f"No se ha podido {_STAGE_ACTIONS.get(stage, 'procesar el documento')}"

    if kind == "conexion":
        return UserMessage(
            f"{failed} porque no se ha podido conectar con Groq, el servicio que "
            "analiza las imágenes.",
            f"Comprueba tu conexión a internet. {_RETRY}",
        )
    if kind == "cuota" or status_code == 429:
        return UserMessage(
            f"{failed} porque se ha alcanzado el límite de uso de Groq. La cuenta "
            "tiene un máximo de peticiones por minuto y de tokens por día.",
            "Espera un par de minutos y vuelve a pulsar «Procesar documento». Si "
            "sigue sin funcionar, se ha agotado el límite diario: inténtalo mañana.",
        )
    if status_code == 401:
        return UserMessage(
            f"{failed} porque Groq no acepta la clave de acceso configurada.",
            "Revisa que `GROQ_API_KEY` del fichero `.env` sea una clave válida y "
            "reinicia la app.",
        )
    if status_code == 403:
        return UserMessage(
            f"{failed} porque la cuenta de Groq no tiene permiso para usar el "
            "modelo configurado.",
            "Revisa `GROQ_MODEL` en el fichero `.env` o pide acceso a ese modelo "
            f"en Groq, y reinicia la app. {_REPORT}",
        )
    if status_code == 404 or error_code == "model_not_found":
        return UserMessage(
            f"{failed} porque Groq no encuentra el modelo configurado.",
            "Revisa que `GROQ_MODEL` del fichero `.env` sea un modelo de visión "
            "disponible en Groq y reinicia la app.",
        )
    if status_code == 413 or error_code == "request_too_large":
        return UserMessage(
            f"{failed} porque la imagen es demasiado grande para enviarla a Groq.",
            "Reduce el tamaño o la resolución de la imagen, vuelve a subirla y "
            "pulsa «Procesar documento».",
        )
    if error_code == "json_validate_failed":
        return UserMessage(
            f"{failed}: el modelo ha devuelto una respuesta con un formato que no "
            "es el esperado. Ocurre de vez en cuando y no indica un problema con "
            "el documento.",
            f"{_RETRY} Si vuelve a fallar varias veces, prueba con una imagen más "
            "nítida.",
        )
    if status_code in (400, 422):
        return UserMessage(
            f"{failed} porque Groq ha rechazado la petición.",
            "Comprueba que la imagen es una factura médica o un informe de alta "
            f"legible y vuelve a pulsar «Procesar documento». {_REPORT}",
        )
    if (status_code is not None and status_code >= 500) or kind == "api":
        return UserMessage(
            f"{failed} porque Groq, el servicio que analiza las imágenes, tiene un "
            "problema temporal.",
            f"Espera unos minutos. {_RETRY}",
        )
    if kind == "respuesta" and stage == STAGE_CLASSIFICATION:
        return UserMessage(
            f"{failed}: el modelo no lo ha reconocido como una factura médica ni "
            "como un informe de alta.",
            f"Comprueba que la imagen es uno de esos dos tipos de documento. {_RETRY}",
        )
    if kind == "respuesta":
        return UserMessage(
            f"{failed}: el modelo ha devuelto una respuesta que no se puede usar.",
            _RETRY,
        )
    return UserMessage(f"{failed} por un error inesperado.", f"{_RETRY} {_REPORT}")
