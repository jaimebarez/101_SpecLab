"""Recuperación de documentación técnica desde ChromaDB.

Este módulo solo decide qué buscar y devuelve documentos; cómo se presentan al modelo
lo decide la cadena que los usa (speclab/generacion/cadenas.py).
"""

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from speclab.config import SEARCH_K
from speclab.conocimiento.almacen import Tarea, abrir_base, base_disponible, crear_embeddings
from speclab.dominio.tipos import METADATO_FUENTE
from speclab.excepciones import BaseDocumentalNoDisponible

LONGITUD_CONSULTA_PRD = 1500  # El inicio del PRD (introducción y objetivos) resume el producto.


def crear_recuperador(api_key: str, k: int = SEARCH_K) -> BaseRetriever:
    """Abre la base una vez y devuelve un recuperador de los k documentos más próximos."""
    if not base_disponible():
        raise BaseDocumentalNoDisponible("La base documental no está disponible.")
    embeddings = crear_embeddings(api_key, Tarea.CONSULTA)
    return abrir_base(embeddings).as_retriever(search_kwargs={"k": k})


def recuperar_documentos(consulta: str, api_key: str, k: int = SEARCH_K) -> list[Document]:
    """Devuelve los k documentos del corpus más próximos a la consulta (firma de la plantilla)."""
    return crear_recuperador(api_key, k).invoke(consulta)


def consultas_tecnicas(prd_markdown: str, preferencias: str) -> list[str]:
    """Consultas para el documento técnico: las preferencias (si las hay) y el resumen del PRD."""
    preferencias_limpias = preferencias.strip()
    consultas = [preferencias_limpias] if preferencias_limpias else []
    consultas.append(prd_markdown[:LONGITUD_CONSULTA_PRD])
    return consultas


def recuperar_contexto_tecnico(prd_markdown: str, preferencias: str, recuperador: BaseRetriever) -> list[Document]:
    """Consulta el corpus una sola vez por documento técnico (no en cada turno).

    Lanza las consultas técnicas con el mismo recuperador, elimina duplicados por fuente
    y conserva el orden de aparición.
    """
    vistos, documentos = set(), []
    for consulta in consultas_tecnicas(prd_markdown, preferencias):
        for documento in recuperador.invoke(consulta):
            fuente = documento.metadata.get(METADATO_FUENTE)
            if fuente not in vistos:
                vistos.add(fuente)
                documentos.append(documento)
    return documentos
