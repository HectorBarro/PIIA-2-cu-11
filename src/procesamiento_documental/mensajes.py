"""Mensajes de error para quien usa la app: qué ha pasado y qué puede hacer.

Traducen los fallos de Groq, que llegan en inglés y con detalles técnicos, a un
texto en castellano. El texto original se conserva aparte como detalle técnico.
"""

from dataclasses import dataclass
from typing import Final

from procesamiento_documental.pipeline import STAGE_CLASSIFICATION, STAGE_EXTRACTION

# Etapas de la interfaz que no son de la tubería de `pipeline.py`.
STAGE_QUESTION: Final = "consulta"
STAGE_ADDITIONAL_FIELD: Final = "extracción de campo adicional"

# Motivos de fallo que se detectan antes de llamar al modelo o al leer su
# respuesta. Completan los tipos de `ModelError.kind` («conexion», «cuota», «api»
# y «respuesta», que también se usa para una respuesta que no se puede leer).
KIND_IMAGE: Final = "imagen"
KIND_CONFIGURATION: Final = "configuracion"
KIND_NO_DOCUMENT: Final = "sin_documento"
KIND_EMPTY_QUESTION: Final = "pregunta_vacia"
KIND_EMPTY_FIELD_NAME: Final = "campo_vacio"
KIND_FIELD_NOT_FOUND: Final = "campo_no_encontrado"
KIND_INVALID_RESPONSE: Final = "respuesta"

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


@dataclass(frozen=True)
class _Stage:
    """Cómo nombrar una etapa en los mensajes.

    `action` completa «No se ha podido…», `retry` es la frase que explica cómo
    repetir, `again` lo mismo para unirlo a otra frase, y `uses_image` dice si la
    etapa envía la imagen a Groq.
    """

    action: str
    retry: str
    again: str
    uses_image: bool


_PROCESS = _Stage(
    "procesar el documento",
    "Pulsa «Procesar documento» para intentarlo de nuevo.",
    "vuelve a pulsar «Procesar documento»",
    uses_image=True,
)
_STAGES = {
    STAGE_CLASSIFICATION: _Stage(
        "identificar el tipo de documento",
        _PROCESS.retry,
        _PROCESS.again,
        uses_image=True,
    ),
    STAGE_EXTRACTION: _Stage(
        "extraer los datos del documento",
        _PROCESS.retry,
        _PROCESS.again,
        uses_image=True,
    ),
    STAGE_QUESTION: _Stage(
        "responder a la pregunta",
        "Vuelve a enviar la pregunta para intentarlo de nuevo.",
        "vuelve a enviar la pregunta",
        uses_image=False,
    ),
    STAGE_ADDITIONAL_FIELD: _Stage(
        "extraer el campo adicional",
        "Pulsa «Extraer campo de la imagen» para intentarlo de nuevo.",
        "vuelve a pulsar «Extraer campo de la imagen»",
        uses_image=True,
    ),
}

# La imagen no se ha podido preparar para enviarla: no es un JPEG ni un PNG.
IMAGE_ERROR_MESSAGE = UserMessage(
    "No se ha podido procesar el documento porque el fichero no es una imagen "
    "JPEG válida.",
    "Sube el documento como imagen JPEG y vuelve a pulsar «Procesar documento».",
)
CONFIGURATION_ERROR_MESSAGE = UserMessage(
    "No se puede usar Groq, el servicio que analiza los documentos, porque falta "
    "su configuración.",
    "Añade `GROQ_API_KEY` y `GROQ_MODEL` al fichero `.env` de la raíz del proyecto "
    "y reinicia la app.",
)
EMPTY_QUESTION_MESSAGE = UserMessage(
    "No se ha enviado la pregunta porque está vacía.",
    "Escribe una pregunta sobre el documento y envíala.",
)
EMPTY_FIELD_NAME_MESSAGE = UserMessage(
    "No se ha podido buscar el campo porque no se ha escrito su nombre.",
    "Escribe el nombre del dato que buscas, por ejemplo «número de habitación», y "
    "pulsa «Extraer campo de la imagen».",
)
FIELD_NOT_FOUND_MESSAGE = UserMessage(
    "El modelo no ha encontrado ese campo en la imagen del documento.",
    "Comprueba que el dato aparece en la imagen y prueba con otro nombre, por "
    "ejemplo el que usa el propio documento. Después pulsa «Extraer campo de la "
    "imagen».",
)
# El OCR local falló al procesar el documento: el resto de la app sigue sirviendo.
OCR_ERROR_MESSAGE = UserMessage(
    "No se ha podido localizar el texto en la imagen, así que el chat no podrá "
    "señalar en ella dónde está cada dato.",
    "Puedes revisar, exportar y consultar el documento igualmente. Para volver a "
    "intentarlo, pulsa «Procesar documento».",
)
OCR_UNAVAILABLE_NOTE = (
    "No se puede señalar en la imagen dónde está el dato porque no se pudo "
    "localizar su texto al procesar el documento."
)
OCR_DRAW_ERROR_NOTE = (
    "No se ha podido marcar en la imagen dónde está el dato. La respuesta sigue "
    "siendo válida."
)


def model_error_message(
    stage: str | None,
    kind: str | None = None,
    status_code: int | None = None,
    error_code: str | None = None,
) -> UserMessage:
    """Mensaje para un fallo en `stage`, con los datos de `ModelError`.

    `kind`, `status_code` y `error_code` son los atributos de `ModelError`, o uno
    de los motivos `KIND_*` de este módulo si el fallo se detecta sin el modelo.
    Si faltan todos, el mensaje es genérico.
    """
    stage_info = _STAGES.get(stage, _PROCESS)
    failed = f"No se ha podido {stage_info.action}"
    retry = stage_info.retry

    local_message = _local_error_message(kind, failed)
    if local_message is not None:
        return local_message

    if kind == "conexion":
        return UserMessage(
            f"{failed} porque no se ha podido conectar con Groq, el servicio que "
            "analiza los documentos.",
            f"Comprueba tu conexión a internet. {retry}",
        )
    if kind == "cuota" or status_code == 429:
        return UserMessage(
            f"{failed} porque se ha alcanzado el límite de uso de Groq. La cuenta "
            "tiene un máximo de peticiones por minuto y de tokens por día.",
            f"Espera un par de minutos y {stage_info.again}. Si sigue sin "
            "funcionar, se ha agotado el límite diario: inténtalo mañana.",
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
    too_large = status_code == 413 or error_code == "request_too_large"
    if too_large and stage_info.uses_image:
        return UserMessage(
            f"{failed} porque la imagen es demasiado grande para enviarla a Groq.",
            "Reduce el tamaño o la resolución de la imagen, súbela de nuevo y "
            f"{stage_info.again}.",
        )
    if error_code == "json_validate_failed":
        image_hint = (
            " Si vuelve a fallar varias veces, prueba con una imagen más nítida."
            if stage_info.uses_image
            else ""
        )
        return UserMessage(
            f"{failed}: el modelo ha devuelto una respuesta con un formato que no "
            "es el esperado. Ocurre de vez en cuando y no indica un problema con "
            "el documento.",
            f"{retry}{image_hint}",
        )
    if status_code in (400, 413, 422):
        if stage_info.uses_image:
            action = (
                "Comprueba que la imagen es una factura médica o un informe de alta "
                f"legible y {stage_info.again}. {_REPORT}"
            )
        else:
            action = f"{retry} {_REPORT}"
        return UserMessage(f"{failed} porque Groq ha rechazado la petición.", action)
    if (status_code is not None and status_code >= 500) or kind == "api":
        return UserMessage(
            f"{failed} porque Groq, el servicio que analiza los documentos, tiene "
            "un problema temporal.",
            f"Espera unos minutos. {retry}",
        )
    if kind == KIND_INVALID_RESPONSE and stage == STAGE_CLASSIFICATION:
        return UserMessage(
            f"{failed}: el modelo no lo ha reconocido como una factura médica ni "
            "como un informe de alta.",
            f"Comprueba que la imagen es uno de esos dos tipos de documento. {retry}",
        )
    if kind == KIND_INVALID_RESPONSE:
        return UserMessage(
            f"{failed}: el modelo ha devuelto una respuesta que no se puede usar.",
            retry,
        )
    return UserMessage(f"{failed} por un error inesperado.", f"{retry} {_REPORT}")


def _local_error_message(kind: str | None, failed: str) -> UserMessage | None:
    """Mensaje para un motivo que no viene de Groq, o `None` si `kind` no lo es."""
    if kind == KIND_NO_DOCUMENT:
        return UserMessage(
            f"{failed} porque el documento todavía no se ha procesado correctamente.",
            "En la pestaña «Documento», pulsa «Procesar documento» y espera a que "
            "aparezcan los datos extraídos.",
        )
    return {
        KIND_IMAGE: IMAGE_ERROR_MESSAGE,
        KIND_CONFIGURATION: CONFIGURATION_ERROR_MESSAGE,
        KIND_EMPTY_QUESTION: EMPTY_QUESTION_MESSAGE,
        KIND_EMPTY_FIELD_NAME: EMPTY_FIELD_NAME_MESSAGE,
        KIND_FIELD_NOT_FOUND: FIELD_NOT_FOUND_MESSAGE,
    }.get(kind)
