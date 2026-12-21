"""Acceso compartido a la base vectorial: modelo de embeddings y colección de ChromaDB.

Es el único sitio que sabe qué proveedor de embeddings se usa y dónde vive la colección,
para que indexación y consulta no puedan desincronizarse.
"""

import sqlite3
from enum import StrEnum
from pathlib import Path

from chromadb import PersistentClient
from chromadb.api import ClientAPI
from chromadb.errors import NotFoundError
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pydantic import SecretStr

from speclab import config
from speclab.config import COLLECTION_NAME, EMBEDDING_MODEL


class Tarea(StrEnum):
    """Tipo de tarea de los embeddings de Gemini: el mismo modelo se ajusta a cada uso."""

    DOCUMENTO = "RETRIEVAL_DOCUMENT"  # Al indexar.
    CONSULTA = "RETRIEVAL_QUERY"  # Al buscar.


def crear_embeddings(api_key: str, tarea: Tarea) -> Embeddings:
    """Modelo de embeddings común a la indexación y a la consulta."""
    return GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL, task_type=tarea.value, api_key=SecretStr(api_key))


def crear_cliente(ruta: Path | None = None) -> ClientAPI:
    # La ruta por defecto se lee al llamar (no al importar) para poder cambiarla en las pruebas.
    return PersistentClient(path=str(ruta or config.CHROMA_DB_PATH))


def base_disponible(ruta: Path | None = None, coleccion: str = COLLECTION_NAME) -> bool:
    """Indica si existe la colección y contiene documentos (sin llamar al proveedor)."""
    ruta = ruta or config.CHROMA_DB_PATH
    if not (ruta / "chroma.sqlite3").is_file():
        return False
    try:
        return crear_cliente(ruta).get_collection(coleccion).count() > 0
    except (NotFoundError, OSError, sqlite3.Error):
        return False


def vaciar_coleccion(cliente: ClientAPI, coleccion: str = COLLECTION_NAME) -> None:
    """Borra solo la colección de SpecLab, si existe; el resto de la base no se toca."""
    try:
        cliente.delete_collection(name=coleccion)
    except (NotFoundError, ValueError):
        pass


def abrir_base(
    embeddings: Embeddings, cliente: ClientAPI | None = None, crear: bool = False, coleccion: str = COLLECTION_NAME
) -> Chroma:
    return Chroma(
        client=cliente or crear_cliente(),
        collection_name=coleccion,
        embedding_function=embeddings,
        create_collection_if_not_exists=crear,
    )
