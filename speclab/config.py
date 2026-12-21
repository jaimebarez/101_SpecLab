"""Rutas y parámetros compartidos. Al importarse carga .env, si existe."""

import os
import tomllib
from pathlib import Path

from speclab.entorno import leer_env

DIRECTORIO = Path(__file__).resolve().parent.parent  # Raíz del repositorio (este fichero está en speclab/).
CORPUS_PATH = DIRECTORIO / "corpus"
CHROMA_DB_PATH = DIRECTORIO / "chroma_db"
COLLECTION_NAME = "speclab"
EMBEDDING_MODEL = "gemini-embedding-001"
MODELOS = ["gemini-flash-latest", "gemini-pro-latest"]
TEMPERATURE = 0.2
SEARCH_K = 3
BATCH_SIZE = 16
COMANDO_INDEXAR = "uv run python -m speclab.conocimiento.indexador"


def leer_version(pyproject: Path = DIRECTORIO / "pyproject.toml") -> str:
    """Versión del proyecto, leída de pyproject.toml (única fuente; el proyecto no se instala)."""
    try:
        return tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "desconocida"


VERSION = leer_version()


def _cargar_env(archivo: Path = DIRECTORIO / ".env") -> None:
    """Carga GOOGLE_API_KEY y otras variables desde .env en el entorno.

    No pisa las variables que ya estén definidas en el entorno.
    """
    for nombre, valor in leer_env(archivo).items():
        os.environ.setdefault(nombre, valor)


_cargar_env()
