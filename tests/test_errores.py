"""Traducción de excepciones a mensajes para la interfaz."""

import pytest
from google.genai.errors import ClientError, ServerError
from langchain_core.exceptions import ModelAuthenticationError, ModelPermissionDeniedError, ModelRateLimitError
from langchain_google_genai._common import GoogleGenerativeAIError
from langchain_google_genai.chat_models import _handle_client_error

from speclab.errores import CLAVE_INVALIDA, CUOTA_SUPERADA, SIN_BASE, explicar_error
from speclab.excepciones import BaseDocumentalNoDisponible, SalidaInvalida


def error_google(codigo: int, estado: str, motivo: str | None = None, mensaje: str = "fallo") -> ClientError:
    """ClientError con la forma de las respuestas de la API de Gemini."""
    cuerpo = {"error": {"code": codigo, "message": mensaje, "status": estado}}
    if motivo:
        cuerpo["error"]["details"] = [
            {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": motivo, "domain": "googleapis.com"}
        ]
    return ClientError(codigo, cuerpo)


def clave_invalida() -> ClientError:
    return error_google(400, "INVALID_ARGUMENT", "API_KEY_INVALID", "API key not valid. Please pass a valid API key.")


def envuelto(causa: BaseException, clase=RuntimeError) -> BaseException:
    """Excepción con `causa` como __cause__, como hace LangChain con `raise ... from`."""
    try:
        raise clase("envoltorio") from causa
    except BaseException as error:
        return error


def test_sin_base():
    assert explicar_error(BaseDocumentalNoDisponible("x")) == SIN_BASE


def test_salida_invalida():
    mensaje = explicar_error(SalidaInvalida("La salida del modelo no es válida (x)."))
    assert mensaje.startswith("La salida del modelo no es válida (x).")
    assert "Se conserva la última versión válida" in mensaje


@pytest.mark.parametrize("error", [ModelAuthenticationError("401"), ModelPermissionDeniedError("403")])
def test_errores_de_autenticacion_de_langchain(error):
    assert explicar_error(error) == CLAVE_INVALIDA


def test_limite_de_langchain():
    assert explicar_error(ModelRateLimitError("429")) == CUOTA_SUPERADA


def test_clave_invalida_400_envuelta_como_causa():
    assert explicar_error(envuelto(clave_invalida())) == CLAVE_INVALIDA


def test_clave_invalida_como_la_envuelve_langchain_google_genai():
    """El chat convierte el 400 en GoogleInvalidRequestError (no es de autenticación)."""
    with pytest.raises(Exception) as capturado:
        _handle_client_error(clave_invalida(), {"model": "gemini-flash-latest"})
    assert not isinstance(capturado.value, ModelAuthenticationError)
    assert explicar_error(capturado.value) == CLAVE_INVALIDA


def test_clave_invalida_en_embeddings_con_varios_niveles():
    error = envuelto(envuelto(clave_invalida(), GoogleGenerativeAIError), ValueError)
    assert explicar_error(error) == CLAVE_INVALIDA


def test_clave_invalida_como_contexto_implicito():
    """Si se relanza sin `from`, la causa viaja en __context__."""
    try:
        try:
            raise clave_invalida()
        except ClientError:
            raise RuntimeError("relanzada")
    except RuntimeError as error:
        assert explicar_error(error) == CLAVE_INVALIDA


@pytest.mark.parametrize("codigo, estado", [(401, "UNAUTHENTICATED"), (403, "PERMISSION_DENIED")])
def test_401_403_de_google(codigo, estado):
    assert explicar_error(envuelto(error_google(codigo, estado))) == CLAVE_INVALIDA


def test_429_de_google():
    error = envuelto(error_google(429, "RESOURCE_EXHAUSTED"), GoogleGenerativeAIError)
    assert explicar_error(error) == CUOTA_SUPERADA


def test_429_del_chat_como_lo_envuelve_langchain_google_genai():
    with pytest.raises(Exception) as capturado:
        _handle_client_error(error_google(429, "RESOURCE_EXHAUSTED"), {"model": "m"})
    assert explicar_error(capturado.value) == CUOTA_SUPERADA


def test_400_sin_motivo_de_clave_es_generico():
    mensaje = explicar_error(envuelto(error_google(400, "INVALID_ARGUMENT", "OTRO")))
    assert mensaje.startswith("No se ha podido completar la operación:")


def test_error_de_servidor_es_generico():
    mensaje = explicar_error(ServerError(500, {"error": {"status": "INTERNAL"}}))
    assert mensaje.startswith("No se ha podido completar la operación:")


def test_error_generico_se_recorta():
    mensaje = explicar_error(RuntimeError("x" * 1000))
    assert mensaje == "No se ha podido completar la operación: " + "x" * 300
