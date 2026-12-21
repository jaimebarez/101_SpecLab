"""Base vectorial: disponibilidad y vaciado sobre una base Chroma temporal."""

from langchain_core.embeddings import FakeEmbeddings

from dobles import doc
from speclab import config
from speclab.conocimiento import almacen
from speclab.conocimiento.almacen import Tarea, abrir_base, base_disponible, crear_cliente, vaciar_coleccion


def test_la_ruta_por_defecto_es_la_temporal(ruta_base):
    """Comprueba el aislamiento: ninguna prueba abre la base real."""
    assert config.CHROMA_DB_PATH == ruta_base
    assert "chroma_db" in str(ruta_base) and ruta_base != config.DIRECTORIO / "chroma_db"


def test_base_disponible_sin_fichero(ruta_base):
    assert not base_disponible()
    assert not ruta_base.exists()  # No crea la base al comprobarla.


def test_base_disponible_sin_coleccion(ruta_base):
    crear_cliente(ruta_base).create_collection("otra")
    assert (ruta_base / "chroma.sqlite3").is_file()
    assert not base_disponible()


def test_base_disponible_con_coleccion_vacia(ruta_base):
    crear_cliente(ruta_base).create_collection(config.COLLECTION_NAME)
    assert not base_disponible()


def test_base_disponible_con_documentos(ruta_base):
    base = abrir_base(FakeEmbeddings(size=8), cliente=crear_cliente(ruta_base), crear=True)
    base.add_documents([doc("a.md", "hola")])
    assert base_disponible()
    assert base_disponible(ruta_base)


def test_vaciar_coleccion_borra_solo_speclab(ruta_base):
    cliente = crear_cliente(ruta_base)
    cliente.create_collection(config.COLLECTION_NAME)
    cliente.create_collection("otra")
    vaciar_coleccion(cliente)
    assert [c.name for c in cliente.list_collections()] == ["otra"]


def test_vaciar_coleccion_inexistente_no_falla(ruta_base):
    cliente = crear_cliente(ruta_base)
    vaciar_coleccion(cliente)
    assert cliente.list_collections() == []


def test_crear_embeddings_usa_modelo_y_tarea(monkeypatch):
    creados = []
    monkeypatch.setattr(
        almacen, "GoogleGenerativeAIEmbeddings", lambda **kwargs: creados.append(kwargs) or "embeddings"
    )
    assert almacen.crear_embeddings("clave", Tarea.DOCUMENTO) == "embeddings"
    almacen.crear_embeddings("clave", Tarea.CONSULTA)
    assert [c["task_type"] for c in creados] == ["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]
    assert all(c["model"] == config.EMBEDDING_MODEL and c["api_key"].get_secret_value() == "clave" for c in creados)
