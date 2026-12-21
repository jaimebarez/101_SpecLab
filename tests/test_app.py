"""Interfaz Streamlit con AppTest y dobles de las funciones que importa app.py.

app.py hace `from módulo import función` en cada ejecución, así que basta con
sustituir el atributo del módulo de origen antes de ejecutar la app.
"""

import langchain_google_genai
import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.exceptions import ModelRateLimitError
from streamlit.testing.v1 import AppTest

from conftest import RAIZ
from dobles import doc, documento_valido, prd_valido
from speclab import config
from speclab.config import COLLECTION_NAME, VERSION
from speclab.conocimiento import almacen, indexador, rag
from speclab.conocimiento.almacen import crear_cliente
from speclab.conocimiento.indexador import indexar_documentos
from speclab.dominio.tipos import Fase
from speclab.errores import CUOTA_SUPERADA
from speclab.excepciones import SalidaInvalida
from speclab.generacion import cadenas

TIEMPO = 120  # Segundos: la primera ejecución importa LangChain y Chroma, que tardan en cargar.


class ModeloChatFalso:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class Registro:
    """Dobles de las funciones que llaman a Gemini o al RAG, con contadores."""

    def __init__(self):
        self.llamadas = {"conversacion": 0, "prd": 0, "documento": 0, "crear_recuperador": 0, "recuperar": 0}
        self.fallo_documento: Exception | None = None
        self.fallo_prd: Exception | None = None

    def responder_conversacion(self, mensaje, historial, fase, llm):
        self.llamadas["conversacion"] += 1
        return f"Respuesta ({Fase(fase).value}) a: {mensaje}"

    def generar_prd(self, historial, llm):
        self.llamadas["prd"] += 1
        if self.fallo_prd:
            raise self.fallo_prd
        return prd_valido(introduccion=f"Versión {self.llamadas['prd']}")

    def crear_recuperador(self, api_key):
        self.llamadas["crear_recuperador"] += 1
        return "recuperador"

    def recuperar_contexto_tecnico(self, prd_markdown, preferencias, recuperador):
        assert recuperador == "recuperador"
        self.llamadas["recuperar"] += 1
        return [doc("backend/fastapi.md", "FastAPI")]

    def generar_documento_tecnico(self, prd_markdown, preferencias, recuperados, llm):
        self.llamadas["documento"] += 1
        if self.fallo_documento:
            raise self.fallo_documento
        return documento_valido(contexto_restricciones=f"Versión {self.llamadas['documento']}")

    @property
    def rag(self) -> int:
        return self.llamadas["crear_recuperador"] + self.llamadas["recuperar"]


@pytest.fixture
def registro(monkeypatch) -> Registro:
    r = Registro()
    monkeypatch.setattr(langchain_google_genai, "ChatGoogleGenerativeAI", ModeloChatFalso)
    monkeypatch.setattr(almacen, "base_disponible", lambda *a, **k: True)
    for nombre in ("responder_conversacion", "generar_prd", "generar_documento_tecnico"):
        monkeypatch.setattr(cadenas, nombre, getattr(r, nombre))
    for nombre in ("crear_recuperador", "recuperar_contexto_tecnico"):
        monkeypatch.setattr(rag, nombre, getattr(r, nombre))
    return r


def nueva_app() -> AppTest:
    return AppTest.from_file(str(RAIZ / "app.py"), default_timeout=TIEMPO)


def boton(at: AppTest, etiqueta: str):
    encontrados = [b for b in at.button if b.label == etiqueta]
    assert encontrados, f"No hay botón «{etiqueta}»: {[b.label for b in at.button]}"
    return encontrados[0]


def escribir(at: AppTest, texto: str) -> None:
    at.chat_input[0].set_value(texto).run()
    assert not at.exception


def pulsar(at: AppTest, etiqueta: str) -> None:
    boton(at, etiqueta).click().run()
    assert not at.exception


def test_arranca_sin_clave_y_muestra_el_aviso(monkeypatch):
    monkeypatch.setattr(langchain_google_genai, "ChatGoogleGenerativeAI", ModeloChatFalso)
    at = nueva_app().run()
    assert not at.exception
    assert at.text_input[0].value == ""
    assert any("Introduce tu Google API key" in i.value for i in at.info)
    assert at.chat_input[0].disabled
    assert boton(at, "Generar PRD").disabled
    assert boton(at, "Generar documento técnico").disabled
    assert boton(at, "Indexar corpus").disabled
    # Sin base en la ruta temporal: aviso en la barra lateral.
    assert any("No hay base documental" in w.value for w in at.sidebar.warning)
    assert at.sidebar.caption[0].value == f"SpecLab v{VERSION}"


def test_recorrido_completo_y_rag_solo_en_el_documento_tecnico(monkeypatch, registro):
    monkeypatch.setenv("GOOGLE_API_KEY", "clave-falsa")
    at = nueva_app().run()
    assert not at.exception
    assert not any("Introduce tu Google API key" in i.value for i in at.info)
    assert boton(at, "Generar PRD").disabled  # Aún no hay descripción del producto.

    escribir(at, "Quiero una app de tareas para equipos")
    sesion = at.session_state["sesion"]
    assert registro.llamadas["conversacion"] == 1
    assert sesion.mensajes[-1].contenido.startswith("Respuesta (producto)")

    pulsar(at, "Generar PRD")
    sesion = at.session_state["sesion"]
    assert sesion.prd is not None and sesion.fase == Fase.TECNICA
    assert any(s.value == "PRD generado." for s in at.success)
    assert boton(at, "Actualizar PRD")

    escribir(at, "Usaremos Python y despliegue en la nube")
    sesion = at.session_state["sesion"]
    assert sesion.mensajes[-1].contenido.startswith("Respuesta (tecnica)")
    assert sesion.preferencias_tecnicas == ["Usaremos Python y despliegue en la nube"]
    assert registro.rag == 0  # Ni la conversación ni el PRD consultan el RAG.

    pulsar(at, "Generar documento técnico")
    sesion = at.session_state["sesion"]
    assert registro.llamadas["crear_recuperador"] == 1
    assert registro.llamadas["recuperar"] == 1
    assert sesion.documento_tecnico.contexto_restricciones == "Versión 1"
    assert [f.fuente for f in sesion.fuentes_recuperadas] == ["backend/fastapi.md"]
    assert any(s.value == "Documento técnico generado." for s in at.success)

    # Volver a dibujar la app (pestañas, descargas) no llama al modelo ni al RAG.
    llamadas = dict(registro.llamadas)
    at.run()
    at.run()
    assert not at.exception
    assert registro.llamadas == llamadas
    assert any("# PRD" in m.value for m in at.markdown)
    assert any("# Documento técnico" in m.value for m in at.markdown)

    # Otro mensaje técnico: tampoco consulta el RAG, pero deja el documento pendiente.
    escribir(at, "Mejor con PostgreSQL")
    assert registro.rag == 2
    assert at.session_state["sesion"].documento_tecnico_pendiente
    assert any("documento técnico está desactualizado" in w.value for w in at.warning)


def test_fallo_del_documento_tecnico_conserva_la_version_anterior(monkeypatch, registro):
    monkeypatch.setenv("GOOGLE_API_KEY", "clave-falsa")
    at = nueva_app().run()
    escribir(at, "Quiero una app de tareas")
    pulsar(at, "Generar PRD")
    pulsar(at, "Generar documento técnico")
    escribir(at, "Mejor con PostgreSQL")
    sesion = at.session_state["sesion"]
    anterior = (
        sesion.documento_tecnico,
        sesion.documento_tecnico_markdown,
        sesion.fuentes_recuperadas,
        len(sesion.mensajes),
    )
    assert sesion.documento_tecnico_pendiente

    registro.fallo_documento = SalidaInvalida("La salida del modelo no es válida (x).")
    pulsar(at, "Actualizar documento técnico")
    sesion = at.session_state["sesion"]
    assert registro.llamadas["recuperar"] == 2  # El RAG se activó en esta acción.
    assert (
        sesion.documento_tecnico,
        sesion.documento_tecnico_markdown,
        sesion.fuentes_recuperadas,
        len(sesion.mensajes),
    ) == anterior
    assert sesion.documento_tecnico_pendiente  # Sigue pendiente: no se actualizó.
    assert any("Se conserva la última versión válida" in e.value for e in at.error)
    assert not any(s.value == "Documento técnico generado." for s in at.success)


def test_fallo_del_prd_conserva_la_version_anterior(monkeypatch, registro):
    monkeypatch.setenv("GOOGLE_API_KEY", "clave-falsa")
    at = nueva_app().run()
    escribir(at, "Quiero una app de tareas")
    pulsar(at, "Generar PRD")
    pulsar(at, "Generar documento técnico")
    pulsar(at, "Corregir el producto")
    assert at.session_state["sesion"].fase == Fase.PRODUCTO
    escribir(at, "Añade notificaciones")
    sesion = at.session_state["sesion"]
    assert sesion.prd_pendiente and not sesion.documento_tecnico_pendiente
    assert any("correcciones posteriores a este PRD" in w.value for w in at.warning)
    prd, markdown = sesion.prd, sesion.prd_markdown

    registro.fallo_prd = ModelRateLimitError("429")
    pulsar(at, "Actualizar PRD")
    sesion = at.session_state["sesion"]
    assert (sesion.prd, sesion.prd_markdown) == (prd, markdown)
    assert sesion.fase == Fase.PRODUCTO and sesion.prd_pendiente
    assert any(e.value == CUOTA_SUPERADA for e in at.error)

    registro.fallo_prd = None
    pulsar(at, "Actualizar PRD")
    sesion = at.session_state["sesion"]
    assert sesion.prd.introduccion == "Versión 3"
    assert not sesion.prd_pendiente and sesion.documento_tecnico_pendiente
    assert sesion.fase == Fase.TECNICA
    assert registro.llamadas["recuperar"] == 1  # Actualizar el PRD no consulta el RAG.


def test_fallo_de_la_conversacion_no_anade_mensajes(monkeypatch, registro):
    monkeypatch.setenv("GOOGLE_API_KEY", "clave-falsa")

    def falla(*args, **kwargs):
        raise ModelRateLimitError("429")

    monkeypatch.setattr(cadenas, "responder_conversacion", falla)
    at = nueva_app().run()
    escribir(at, "Hola")
    assert len(at.session_state["sesion"].mensajes) == 1
    assert any(e.value == CUOTA_SUPERADA for e in at.error)


def test_documento_tecnico_sin_base_muestra_mensaje(monkeypatch, registro):
    monkeypatch.setenv("GOOGLE_API_KEY", "clave-falsa")
    at = nueva_app().run()
    escribir(at, "Quiero una app de tareas")
    pulsar(at, "Generar PRD")

    def sin_base(api_key):
        raise rag.BaseDocumentalNoDisponible("La base documental no está disponible.")

    monkeypatch.setattr(rag, "crear_recuperador", sin_base)
    pulsar(at, "Generar documento técnico")
    sesion = at.session_state["sesion"]
    assert sesion.documento_tecnico is None and sesion.prd is not None
    assert any("No hay base documental" in e.value for e in at.error)


# --- Botón «Indexar corpus» ---------------------------------------------------------------
class EmbeddingsSinCuota(DeterministicFakeEmbedding):
    def embed_documents(self, textos):
        raise ModelRateLimitError("429 RESOURCE_EXHAUSTED")


@pytest.fixture
def corpus_pequeno(monkeypatch, tmp_path):
    raiz = tmp_path / "corpus"
    (raiz / "backend").mkdir(parents=True)
    (raiz / "backend" / "fastapi.md").write_text("# FastAPI\n\nFramework web ligero.\n")
    (raiz / "backend" / "django.md").write_text("# Django\n\nFramework completo.\n")
    (raiz / "seguridad.md").write_text("# Seguridad\n\nBuenas prácticas.\n")
    monkeypatch.setattr(config, "CORPUS_PATH", raiz)
    return raiz


@pytest.fixture
def app_con_clave(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "clave-falsa")
    monkeypatch.setattr(langchain_google_genai, "ChatGoogleGenerativeAI", ModeloChatFalso)


def test_indexar_corpus_desde_la_barra_lateral(monkeypatch, ruta_base, corpus_pequeno, app_con_clave):
    monkeypatch.setattr(indexador, "crear_embeddings", lambda clave, tarea: DeterministicFakeEmbedding(size=8))
    at = nueva_app().run()
    assert any("No hay base documental" in w.value for w in at.sidebar.warning)
    pulsar(at, "Indexar corpus")
    assert any("Corpus indexado: 3 documentos." in s.value for s in at.success)
    assert any("Base documental lista" in s.value for s in at.sidebar.success)
    assert crear_cliente(ruta_base).get_collection(COLLECTION_NAME).count() == 3


def test_fallo_al_indexar_desde_la_barra_lateral_conserva_la_base(
    monkeypatch, ruta_base, corpus_pequeno, app_con_clave
):
    indexar_documentos([doc("a.md", "A"), doc("b.md", "B")], DeterministicFakeEmbedding(size=8))
    monkeypatch.setattr(indexador, "crear_embeddings", lambda clave, tarea: EmbeddingsSinCuota(size=8))
    at = nueva_app().run()
    pulsar(at, "Indexar corpus")
    assert [e.value for e in at.error] == [CUOTA_SUPERADA]
    assert any("Base documental lista" in s.value for s in at.sidebar.success)
    assert crear_cliente(ruta_base).get_collection(COLLECTION_NAME).count() == 2
