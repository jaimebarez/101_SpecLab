"""Integración con la API real de Google: las «Comprobaciones al finalizar» del enunciado.

No se ejecutan por defecto: `uv run --group dev pytest -m integracion`. Los dos primeros usan
la clave de `.env` (o de GOOGLE_API_KEY) y se saltan si no la hay; el de clave inválida usa
una clave falsa y se ejecuta siempre. Gastan unas 10 llamadas a la API.

Comprueban estructura y propiedades, no texto exacto: Gemini no responde siempre igual.
Un 429 (cuota) o un error 5xx del proveedor salta la prueba en vez de fallar, porque no es
un error de SpecLab.
"""

import shutil
from contextlib import contextmanager

import pytest
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.exceptions import ModelRateLimitError
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

from conftest import RAIZ
from dobles import prd_valido
from speclab.config import MODELOS, TEMPERATURE
from speclab.conocimiento.almacen import Tarea, crear_embeddings
from speclab.conocimiento.rag import crear_recuperador, recuperar_contexto_tecnico
from speclab.dominio.tipos import Fase
from speclab.errores import CLAVE_INVALIDA, _error_api, explicar_error
from speclab.exportadores import documento_tecnico_a_markdown, historias_a_csv, prd_a_markdown
from speclab.generacion.cadenas import (
    a_historial,
    generar_documento_tecnico,
    generar_prd,
    responder_conversacion,
    validar_prd,
)
from speclab.sesion import Sesion

pytestmark = pytest.mark.integracion

# Sin el formato de una clave real («AIza» + 35 caracteres): el detector de secretos de
# scripts/preflight_despliegue.py la tomaría por una clave filtrada.
CLAVE_FALSA = "clave-falsa-para-comprobar-el-mensaje-de-error"


def saltar_si_no_disponible(error: BaseException) -> None:
    """Salta la prueba si Google no puede atenderla (cuota o error del servidor)."""
    api = _error_api(error)
    if isinstance(error, ModelRateLimitError) or (api is not None and (api.code == 429 or api.code >= 500)):
        pytest.skip(f"El proveedor no está disponible ahora: {str(error)[:120]}")


@contextmanager
def proveedor_disponible():
    try:
        yield
    except Exception as error:
        saltar_si_no_disponible(error)
        raise


class ContadorLlamadas(BaseCallbackHandler):
    """Cuenta las llamadas al modelo de chat (conversación y salida estructurada)."""

    def __init__(self):
        self.total = 0

    def on_chat_model_start(self, *args, **kwargs):
        self.total += 1


@pytest.fixture
def base_real(ruta_base):
    """Copia temporal de la base versionada: ni se reindexa ni se modifica la original."""
    shutil.copytree(RAIZ / "chroma_db", ruta_base)
    return ruta_base


@pytest.fixture
def consultas_embeddings(monkeypatch) -> list[str]:
    """Espía las consultas reales al índice (cada búsqueda del RAG calcula un embedding)."""
    consultas: list[str] = []
    original = GoogleGenerativeAIEmbeddings.embed_query

    def espiar(self, texto, *args, **kwargs):
        consultas.append(texto)
        return original(self, texto, *args, **kwargs)

    monkeypatch.setattr(GoogleGenerativeAIEmbeddings, "embed_query", espiar)
    return consultas


def test_recorrido_completo(clave_google, base_real, consultas_embeddings):
    """Idea → PRD → preferencias → documento técnico → corrección → descargas."""
    contador = ContadorLlamadas()
    llm = ChatGoogleGenerativeAI(
        model=MODELOS[0], google_api_key=clave_google, temperature=TEMPERATURE, callbacks=[contador]
    )
    sesion = Sesion()

    def turno(texto: str) -> None:
        respuesta = responder_conversacion(texto, a_historial(sesion.turnos()), sesion.fase, llm)
        assert respuesta.strip()
        sesion.registrar_turno(texto, respuesta)

    with proveedor_disponible():
        # 1. Idea y PRD: la conversación nunca consulta el índice.
        turno(
            "Quiero una web para que una biblioteca de barrio gestione préstamos: los socios "
            "reservan libros y el bibliotecario registra préstamos y devoluciones. Solo hay "
            "dos roles, el préstamo dura 15 días y se avisa por correo al vencer."
        )
        sesion.aplicar_prd(generar_prd(a_historial(sesion.turnos(Fase.PRODUCTO)), llm))
        validar_prd(sesion.prd)
        assert sesion.fase == Fase.TECNICA
        prd_original = sesion.prd_markdown

        # 2. Preferencias y documento técnico: el RAG se activa solo aquí, una vez
        #    (dos búsquedas internas: preferencias y resumen del PRD).
        turno("Backend en Python con FastAPI y PostgreSQL, frontend con React y despliegue en contenedores Docker.")
        assert consultas_embeddings == []
        recuperados = recuperar_contexto_tecnico(
            sesion.prd_markdown, sesion.preferencias, crear_recuperador(clave_google)
        )
        assert len(consultas_embeddings) == 2
        documento = generar_documento_tecnico(sesion.prd_markdown, sesion.preferencias, recuperados, llm)
        sesion.aplicar_documento_tecnico(documento, recuperados)

    # Ortografía: un texto en español de esta longitud siempre tiene tildes o eñes.
    for markdown in (sesion.prd_markdown, sesion.documento_tecnico_markdown):
        assert any(letra in markdown for letra in "áéíóúñÁÉÍÓÚÑ"), "Documento sin tildes ni eñes"

    # Lo que pidió el usuario sale como «confirmada» (no «pendiente» ni sustituido por otra cosa).
    confirmadas = [t.nombre.lower() for t in documento.tecnologias if t.estado == "confirmada"]
    for pedida in ("fastapi", "postgresql", "react", "docker"):
        assert any(pedida in nombre for nombre in confirmadas), f"{pedida} no sale confirmada: {confirmadas}"

    # Las fuentes del documento técnico proceden del corpus y de lo recuperado.
    recuperadas = {d.metadata["source"] for d in recuperados}
    assert documento.tecnologias
    assert documento.fuentes, "El documento técnico no cita ninguna fuente del corpus"
    for fuente in documento.fuentes:
        assert fuente.fuente in recuperadas
        assert (RAIZ / "corpus" / fuente.fuente).is_file()

    with proveedor_disponible():
        # 3. Corrección del producto → Actualizar PRD → el documento técnico queda pendiente.
        sesion.volver_a_producto()
        turno("Corrección: los socios también deben poder dejar una reseña de cada libro que hayan devuelto.")
        assert sesion.prd_pendiente
        sesion.aplicar_prd(generar_prd(a_historial(sesion.turnos(Fase.PRODUCTO)), llm))
    validar_prd(sesion.prd)
    assert not sesion.prd_pendiente
    assert sesion.documento_tecnico_pendiente
    assert sesion.prd_markdown != prd_original
    assert len(consultas_embeddings) == 2  # Ni la corrección ni el PRD.

    # 4. Descargas: coinciden con lo guardado y no llaman al modelo ni al índice.
    llamadas = contador.total
    assert llamadas >= 6  # 3 turnos, 2 PRD y 1 documento técnico (más reintentos, si los hay).
    assert sesion.prd_markdown == prd_a_markdown(sesion.prd)
    assert sesion.historias_csv == historias_a_csv(sesion.prd)
    assert sesion.documento_tecnico_markdown == documento_tecnico_a_markdown(sesion.documento_tecnico)
    assert contador.total == llamadas
    assert len(consultas_embeddings) == 2


def test_rag_recupera_documentos_relevantes(clave_google, base_real, consultas_embeddings):
    """Con embeddings reales, una preferencia por FastAPI recupera su ficha del corpus."""
    with proveedor_disponible():
        recuperados = recuperar_contexto_tecnico(
            prd_a_markdown(prd_valido()), "Backend en Python con FastAPI y PostgreSQL.", crear_recuperador(clave_google)
        )
    fuentes = [d.metadata["source"] for d in recuperados]
    assert "02_backend/fastapi.md" in fuentes
    assert len(fuentes) == len(set(fuentes))  # Sin duplicados.
    assert len(consultas_embeddings) == 2


def test_clave_invalida_da_mensaje_claro_en_chat_y_embeddings():
    """La forma real del error de Google (400 API_KEY_INVALID) se traduce bien por las dos vías."""
    llm = ChatGoogleGenerativeAI(model=MODELOS[0], google_api_key=CLAVE_FALSA, max_retries=0)
    with pytest.raises(Exception) as chat:
        responder_conversacion("Hola", [], Fase.PRODUCTO, llm)
    saltar_si_no_disponible(chat.value)
    assert explicar_error(chat.value) == CLAVE_INVALIDA

    with pytest.raises(Exception) as embeddings:
        crear_embeddings(CLAVE_FALSA, Tarea.CONSULTA).embed_query("FastAPI")
    saltar_si_no_disponible(embeddings.value)
    assert explicar_error(embeddings.value) == CLAVE_INVALIDA
