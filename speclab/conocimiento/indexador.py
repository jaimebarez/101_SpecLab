"""Carga cada Markdown con Unstructured y lo indexa como un documento en ChromaDB."""

import os
from collections.abc import Callable
from getpass import getpass
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from speclab import config
from speclab.config import BATCH_SIZE, COLLECTION_NAME
from speclab.conocimiento.almacen import Tarea, abrir_base, crear_cliente, crear_embeddings, vaciar_coleccion
from speclab.dominio.tipos import METADATO_FUENTE

COLECCION_TEMPORAL = f"{COLLECTION_NAME}_nueva"

Informar = Callable[[str], None]


def _silencio(_: str) -> None:
    pass


# Las rutas por defecto se leen al llamar (no al importar) para poder cambiarlas en las pruebas.
def listar_markdown(corpus: Path | None = None) -> list[Path]:
    corpus = corpus or config.CORPUS_PATH
    archivos = sorted(archivo for archivo in corpus.rglob("*") if archivo.is_file() and archivo.suffix.lower() == ".md")
    if not archivos:
        raise ValueError(f"No hay documentos Markdown en {corpus}")
    return archivos


def metadatos(archivo: Path, corpus: Path | None = None) -> dict[str, str]:
    """Solo metadatos simples (Chroma no admite listas) y sin rutas del equipo."""
    relativa = archivo.relative_to(corpus or config.CORPUS_PATH)
    return {
        METADATO_FUENTE: relativa.as_posix(),
        "area": relativa.parts[0] if len(relativa.parts) > 1 else "",
        "titulo": archivo.stem,
    }


def leer_markdown(archivo: Path) -> str:
    """Texto de un Markdown interpretado por Unstructured, unido en un único bloque.

    Unstructured divide el Markdown en elementos (títulos, párrafos, listas…) y quita su
    sintaxis. Se unen con una línea en blanco, igual que hacía UnstructuredMarkdownLoader
    en modo "single" (langchain-community, retirado: ver DOCUMENTACION.md).
    """
    # Unstructured es pesado y la aplicación solo lo necesita al indexar. La variable oculta
    # el aviso publicitario que imprime al importarse; no afecta a la carga.
    os.environ.setdefault("UNSTRUCTURED_DISABLE_NOTICE", "1")
    from unstructured.partition.md import partition_md

    return "\n\n".join(str(elemento) for elemento in partition_md(filename=str(archivo)))


def cargar_documentos(corpus: Path | None = None, informar: Informar = _silencio) -> list[Document]:
    """Un documento por Markdown, sin fragmentación."""
    corpus = corpus or config.CORPUS_PATH
    documentos = []
    for archivo in listar_markdown(corpus):
        texto = leer_markdown(archivo)
        if not texto.strip():
            informar(f"Aviso: {archivo.name} no tiene texto y se omite.")
            continue
        documentos.append(Document(page_content=texto, metadata=metadatos(archivo, corpus)))
    informar(f"Documentos cargados: {len(documentos)}")
    return documentos


def indexar_documentos(documentos: list[Document], embeddings: Embeddings, informar: Informar = _silencio) -> int:
    """Sustituye la colección por estos documentos y devuelve cuántos ha guardado.

    Se indexa en una colección temporal que solo sustituye a la actual al terminar: si el
    proveedor falla a mitad (clave, cuota, red), la base anterior sigue intacta.
    """
    cliente = crear_cliente()
    vaciar_coleccion(cliente, COLECCION_TEMPORAL)  # Restos de un intento anterior fallido.
    temporal = abrir_base(embeddings, cliente=cliente, crear=True, coleccion=COLECCION_TEMPORAL)
    try:
        # add_documents() calcula los embeddings y guarda texto y metadatos.
        for inicio in range(0, len(documentos), BATCH_SIZE):
            temporal.add_documents(documentos[inicio : inicio + BATCH_SIZE])
            informar(f"Indexados: {min(inicio + BATCH_SIZE, len(documentos))}/{len(documentos)}")
    except Exception:
        vaciar_coleccion(cliente, COLECCION_TEMPORAL)
        raise
    vaciar_coleccion(cliente)  # Para no duplicar registros al reindexar.
    cliente.get_collection(COLECCION_TEMPORAL).modify(name=COLLECTION_NAME)
    base_datos = abrir_base(embeddings, cliente=cliente)

    datos = base_datos.get(include=["documents", "metadatas", "embeddings"])
    for numero, (identificador, texto, datos_doc, vector) in enumerate(
        zip(datos["ids"], datos["documents"], datos["metadatas"], datos["embeddings"]), start=1
    ):
        informar(
            f"{numero:02d} | {datos_doc[METADATO_FUENTE]} | {len(texto)} car. | "
            f"{len(vector)} dim. | id={identificador[:8]}"
        )
    return len(datos["ids"])


def indexar(api_key: str, informar: Informar = _silencio) -> int:
    """Carga el corpus y lo indexa con la clave indicada (lo usan la app y la terminal)."""
    if not api_key.strip():
        raise ValueError("La API key no puede estar vacía. No se ha modificado la base.")
    documentos = cargar_documentos(informar=informar)
    return indexar_documentos(documentos, crear_embeddings(api_key.strip(), Tarea.DOCUMENTO), informar)


def main() -> None:
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        api_key = getpass("Introduce tu API key de Google (entrada oculta): ").strip()
    indexar(api_key, informar=print)


if __name__ == "__main__":
    main()
