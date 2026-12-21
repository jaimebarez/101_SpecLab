"""Traducción de las excepciones a mensajes comprensibles para la interfaz."""

from google.genai.errors import APIError
from langchain_core.exceptions import ModelAuthenticationError, ModelPermissionDeniedError, ModelRateLimitError

from speclab.config import COMANDO_INDEXAR
from speclab.excepciones import BaseDocumentalNoDisponible, SalidaInvalida

CLAVE_INVALIDA = "La clave de Google no es válida o no tiene permisos. Revísala en la barra lateral."
CUOTA_SUPERADA = "Se ha superado la cuota del proveedor. Espera un momento y vuelve a intentarlo."
SIN_BASE = f"No hay base documental. Ejecuta `{COMANDO_INDEXAR}` o pulsa «Indexar corpus» en la barra lateral."


def _error_api(error: BaseException) -> APIError | None:
    """Busca el error HTTP de Google en la cadena de causas (LangChain lo envuelve)."""
    actual: BaseException | None = error
    while actual is not None:
        if isinstance(actual, APIError):
            return actual
        actual = actual.__cause__ or actual.__context__
    return None


def _clave_rechazada(error: APIError) -> bool:
    # Gemini responde 400 INVALID_ARGUMENT (motivo API_KEY_INVALID) a una clave mal escrita.
    return error.code in (401, 403) or (error.code == 400 and "API_KEY_INVALID" in str(error.details))


def explicar_error(error: Exception) -> str:
    """Mensaje para la interfaz; el trabajo válido se conserva en todos los casos."""
    if isinstance(error, BaseDocumentalNoDisponible):
        return SIN_BASE
    if isinstance(error, SalidaInvalida):
        return f"{error} Se conserva la última versión válida; vuelve a intentarlo."
    if isinstance(error, (ModelAuthenticationError, ModelPermissionDeniedError)):
        return CLAVE_INVALIDA
    if isinstance(error, ModelRateLimitError):
        return CUOTA_SUPERADA
    api = _error_api(error)
    if api is not None and _clave_rechazada(api):
        return CLAVE_INVALIDA
    if api is not None and api.code == 429:
        return CUOTA_SUPERADA
    return f"No se ha podido completar la operación: {str(error)[:300]}"
