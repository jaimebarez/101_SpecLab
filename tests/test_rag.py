"""Consultas técnicas y recuperación con un recuperador falso y una base temporal."""

import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from dobles import RecuperadorFalso, doc
from speclab.conocimiento import almacen, rag
from speclab.conocimiento.rag import (
    LONGITUD_CONSULTA_PRD,
    BaseDocumentalNoDisponible,
    consultas_tecnicas,
    crear_recuperador,
    recuperar_contexto_tecnico,
    recuperar_documentos,
)


# --- consultas_tecnicas --------------------------------------------------------------
def test_consultas_con_preferencias():
    assert consultas_tecnicas("# PRD", "  - Python\n") == ["- Python", "# PRD"]


@pytest.mark.parametrize("preferencias", ["", "   \n"])
def test_consultas_sin_preferencias(preferencias):
    assert consultas_tecnicas("# PRD", preferencias) == ["# PRD"]


def test_consulta_del_prd_se_recorta():
    prd = "a" * (LONGITUD_CONSULTA_PRD + 100)
    assert consultas_tecnicas(prd, "") == ["a" * LONGITUD_CONSULTA_PRD]


# --- recuperar_contexto_tecnico ----------------------------------------------------------
def test_recuperar_contexto_dos_consultas_sin_duplicados_y_en_orden():
    recuperador = RecuperadorFalso(
        respuestas={
            "- Python": [doc("b.md", "B1"), doc("a.md", "A1")],
            "# PRD": [doc("a.md", "A2"), doc("c.md", "C"), doc("b.md", "B2")],
        }
    )
    documentos = recuperar_contexto_tecnico("# PRD", "- Python", recuperador)
    assert recuperador.consultas == ["- Python", "# PRD"]
    assert [(d.metadata["source"], d.page_content) for d in documentos] == [
        ("b.md", "B1"),
        ("a.md", "A1"),
        ("c.md", "C"),
    ]


def test_recuperar_contexto_una_consulta_sin_preferencias():
    recuperador = RecuperadorFalso(respuestas={"# PRD": [doc("a.md")]})
    documentos = recuperar_contexto_tecnico("# PRD", "", recuperador)
    assert recuperador.consultas == ["# PRD"]
    assert [d.metadata["source"] for d in documentos] == ["a.md"]


def test_recuperar_contexto_sin_resultados():
    assert recuperar_contexto_tecnico("# PRD", "- x", RecuperadorFalso()) == []


# --- crear_recuperador -----------------------------------------------------------------
def test_sin_base_lanza_base_documental_no_disponible(monkeypatch):
    def no_crear(*args, **kwargs):
        raise AssertionError("No debe crear embeddings si no hay base")

    monkeypatch.setattr(rag, "crear_embeddings", no_crear)
    with pytest.raises(BaseDocumentalNoDisponible):
        crear_recuperador("clave-falsa")
    with pytest.raises(BaseDocumentalNoDisponible):
        recuperar_documentos("consulta", "clave-falsa")


def test_recuperador_sobre_base_temporal(monkeypatch, ruta_base):
    """De extremo a extremo con embeddings deterministas: base temporal → recuperador."""
    embeddings = DeterministicFakeEmbedding(size=16)
    base = almacen.abrir_base(embeddings, cliente=almacen.crear_cliente(ruta_base), crear=True)
    base.add_documents([doc("uno.md", "texto uno"), doc("dos.md", "texto dos"), doc("tres.md", "texto tres")])
    tareas = []

    def embeddings_falsos(api_key, tarea):
        tareas.append(tarea)
        return embeddings

    monkeypatch.setattr(rag, "crear_embeddings", embeddings_falsos)
    resultado = recuperar_documentos("texto dos", "clave-falsa", k=2)
    assert tareas == [almacen.Tarea.CONSULTA]
    assert len(resultado) == 2
    assert resultado[0].metadata["source"] == "dos.md"  # Mismo texto, mismo vector.
