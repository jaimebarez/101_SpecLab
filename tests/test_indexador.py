"""Indexador: metadatos, listado del corpus e indexación en una base temporal."""

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from dobles import doc
from speclab import config
from speclab.config import COLLECTION_NAME
from speclab.conocimiento import indexador
from speclab.conocimiento.almacen import crear_cliente
from speclab.conocimiento.indexador import indexar, indexar_documentos, listar_markdown, metadatos


@pytest.fixture
def corpus(tmp_path):
    raiz = tmp_path / "corpus"
    (raiz / "backend").mkdir(parents=True)
    (raiz / "frontend" / "web").mkdir(parents=True)
    (raiz / "backend" / "fastapi.md").write_text("# FastAPI\n\nFramework web ligero.\n")
    (raiz / "frontend" / "web" / "React.MD").write_text("# React\n\nBiblioteca de interfaz.\n")
    (raiz / "raiz.md").write_text("# Raíz\n\nDocumento en la raíz.\n")
    (raiz / "notas.txt").write_text("No es Markdown")
    return raiz


# --- metadatos ---------------------------------------------------------------------------
def test_metadatos_documento_en_area(corpus):
    assert metadatos(corpus / "backend" / "fastapi.md", corpus) == {
        "source": "backend/fastapi.md",
        "area": "backend",
        "titulo": "fastapi",
    }


def test_metadatos_documento_anidado_y_en_la_raiz(corpus):
    assert metadatos(corpus / "frontend" / "web" / "React.MD", corpus) == {
        "source": "frontend/web/React.MD",
        "area": "frontend",
        "titulo": "React",
    }
    assert metadatos(corpus / "raiz.md", corpus) == {"source": "raiz.md", "area": "", "titulo": "raiz"}


# --- listar_markdown ---------------------------------------------------------------------
def test_listar_markdown_recursivo_ordenado_y_sin_otros_ficheros(corpus):
    assert [p.relative_to(corpus).as_posix() for p in listar_markdown(corpus)] == [
        "backend/fastapi.md",
        "frontend/web/React.MD",
        "raiz.md",
    ]


def test_listar_markdown_corpus_vacio(tmp_path):
    vacio = tmp_path / "vacio"
    vacio.mkdir()
    (vacio / "otro.txt").write_text("x")
    with pytest.raises(ValueError, match="No hay documentos Markdown"):
        listar_markdown(vacio)


def test_listar_markdown_corpus_real():
    assert len(listar_markdown()) == 46


# --- indexar_documentos --------------------------------------------------------------------
def _documentos(n):
    return [doc(f"area/doc{i}.md", f"texto {i}") for i in range(n)]


def test_indexar_documentos_en_base_temporal(monkeypatch, ruta_base):
    monkeypatch.setattr(indexador, "BATCH_SIZE", 2)
    mensajes = []
    documentos = _documentos(5)
    for d, i in zip(documentos, range(5)):
        d.metadata.update({"area": "area", "titulo": f"doc{i}"})
    total = indexar_documentos(documentos, DeterministicFakeEmbedding(size=8), mensajes.append)
    assert total == 5
    assert [m for m in mensajes if m.startswith("Indexados")] == ["Indexados: 2/5", "Indexados: 4/5", "Indexados: 5/5"]
    assert sum(1 for m in mensajes if "| 8 dim." in m) == 5

    coleccion = crear_cliente(ruta_base).get_collection(COLLECTION_NAME)
    datos = coleccion.get(include=["metadatas", "documents"])
    assert sorted(m["source"] for m in datos["metadatas"]) == [f"area/doc{i}.md" for i in range(5)]
    assert all(set(m) == {"source", "area", "titulo"} for m in datos["metadatas"])


def test_reindexar_no_duplica_y_conserva_otras_colecciones(ruta_base):
    crear_cliente(ruta_base).create_collection("otra")
    embeddings = DeterministicFakeEmbedding(size=8)
    indexar_documentos(_documentos(3), embeddings)
    assert indexar_documentos(_documentos(2), embeddings) == 2
    cliente = crear_cliente(ruta_base)
    assert cliente.get_collection(COLLECTION_NAME).count() == 2
    assert sorted(c.name for c in cliente.list_collections()) == sorted([COLLECTION_NAME, "otra"])


class EmbeddingsQueFallan(DeterministicFakeEmbedding):
    """Falla a partir del segundo lote, como un proveedor que agota la cuota a mitad."""

    llamadas: int = 0

    def embed_documents(self, textos):
        self.llamadas += 1
        if self.llamadas > 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return super().embed_documents(textos)


def test_fallo_al_reindexar_conserva_la_base_anterior(monkeypatch, ruta_base):
    monkeypatch.setattr(indexador, "BATCH_SIZE", 2)
    indexar_documentos(_documentos(3), DeterministicFakeEmbedding(size=8))
    with pytest.raises(RuntimeError, match="429"):
        indexar_documentos(_documentos(5), EmbeddingsQueFallan(size=8))
    cliente = crear_cliente(ruta_base)
    assert cliente.get_collection(COLLECTION_NAME).count() == 3
    assert [c.name for c in cliente.list_collections()] == [COLLECTION_NAME]  # Sin restos.


# --- cargar_documentos e indexar -------------------------------------------------------------
def test_cargar_documentos_uno_por_markdown(corpus):
    (corpus / "vacio.md").write_text("   \n")
    mensajes = []
    documentos = indexador.cargar_documentos(corpus, mensajes.append)
    assert [d.metadata for d in documentos] == [
        metadatos(corpus / "backend" / "fastapi.md", corpus),
        metadatos(corpus / "frontend" / "web" / "React.MD", corpus),
        metadatos(corpus / "raiz.md", corpus),
    ]
    assert "Framework web ligero." in documentos[0].page_content
    assert "Aviso: vacio.md no tiene texto y se omite." in mensajes
    assert mensajes[-1] == "Documentos cargados: 3"


def test_indexar_con_clave_vacia_no_toca_la_base(ruta_base):
    with pytest.raises(ValueError, match="no puede estar vacía"):
        indexar("   ")
    assert not ruta_base.exists()


def test_indexar_usa_embeddings_de_documento(monkeypatch, corpus, ruta_base):
    tareas = []

    def embeddings_falsos(api_key, tarea):
        tareas.append((api_key, tarea))
        return DeterministicFakeEmbedding(size=8)

    monkeypatch.setattr(config, "CORPUS_PATH", corpus)
    monkeypatch.setattr(indexador, "crear_embeddings", embeddings_falsos)
    assert indexar("  clave  ") == 3
    assert tareas == [("clave", indexador.Tarea.DOCUMENTO)]
