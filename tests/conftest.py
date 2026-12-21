"""Configuración común de las pruebas.

Garantías para todas las pruebas:
- La clave de `.env` no llega al entorno ni a `config`.
- No se abre la base real `chroma_db/`: CHROMA_DB_PATH apunta a un directorio temporal.
- Chroma no envía telemetría.
- Solo las pruebas marcadas con `integracion` pueden crear clientes de Google y recibir la
  clave (fixture `clave_google`); el resto los tiene bloqueados.
"""

import os
from pathlib import Path

import langchain_google_genai
import pytest

from speclab.entorno import leer_env  # Sin efectos: no carga .env ni importa config.

RAIZ = Path(__file__).resolve().parent.parent


def _leer_clave_real() -> str:
    """Clave para los tests de integración: del entorno o, si no, de .env."""
    clave = os.environ.get("GOOGLE_API_KEY", "").strip()
    return clave or leer_env(RAIZ / ".env").get("GOOGLE_API_KEY", "").strip()


_CLAVE_REAL = _leer_clave_real()

# Antes de importar config: _cargar_env() usa setdefault, así que una variable vacía
# impide que la clave de .env llegue al entorno de las pruebas.
os.environ["GOOGLE_API_KEY"] = ""
os.environ["ANONYMIZED_TELEMETRY"] = "False"

from speclab import config  # noqa: E402
from speclab.conocimiento import almacen  # noqa: E402


class _ProveedorBloqueado:
    """Sustituye a los clientes de Google: cualquier intento de crearlos falla."""

    def __init__(self, *args, **kwargs):
        raise AssertionError("Las pruebas no deben crear clientes de la API de Google")


@pytest.fixture(autouse=True)
def aislar(request, monkeypatch, tmp_path):
    """Base vectorial temporal y sin clave en cada prueba; sin proveedor real salvo integración."""
    monkeypatch.setattr(config, "CHROMA_DB_PATH", tmp_path / "chroma_db")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    if request.node.get_closest_marker("integracion") is None:
        monkeypatch.setattr(almacen, "GoogleGenerativeAIEmbeddings", _ProveedorBloqueado)
        monkeypatch.setattr(langchain_google_genai, "ChatGoogleGenerativeAI", _ProveedorBloqueado)
    yield


@pytest.fixture
def clave_google(request) -> str:
    """Clave real, solo para pruebas de integración; sin clave, la prueba se salta."""
    assert request.node.get_closest_marker("integracion"), "Solo para tests de integración"
    if not _CLAVE_REAL:
        pytest.skip("No hay GOOGLE_API_KEY en el entorno ni en .env")
    return _CLAVE_REAL


@pytest.fixture
def ruta_base(tmp_path) -> Path:
    """La misma ruta temporal que usa config.CHROMA_DB_PATH durante la prueba."""
    return tmp_path / "chroma_db"
