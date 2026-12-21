"""Interfaz Streamlit de SpecLab: dibuja la sesión y coordina las acciones del usuario.

Las reglas de fase y de documentos pendientes están en speclab/sesion.py; las cadenas, en
speclab/generacion/; la recuperación, en speclab/conocimiento/. Aquí solo se leen controles, se llama y se muestra.
"""

import os
from typing import NoReturn

import streamlit as st
from langchain_google_genai import ChatGoogleGenerativeAI
from streamlit.errors import StreamlitSecretNotFoundError

from speclab.config import MODELOS, TEMPERATURE, VERSION
from speclab.conocimiento.almacen import base_disponible
from speclab.conocimiento.indexador import indexar, listar_markdown
from speclab.conocimiento.rag import crear_recuperador, recuperar_contexto_tecnico
from speclab.dominio.tipos import TITULOS_FASE, Fase
from speclab.errores import explicar_error
from speclab.exportadores import FICHERO_DOCUMENTO_TECNICO, FICHERO_HISTORIAS, FICHERO_PRD
from speclab.generacion.cadenas import a_historial, generar_documento_tecnico, generar_prd, responder_conversacion
from speclab.iconos import Icono
from speclab.sesion import Sesion
from speclab.texto import parrafo

st.set_page_config(page_title="SpecLab", page_icon=Icono.APP, layout="wide")
st.title("SpecLab")
st.caption("Asistente para definir productos de software")


def iniciar_estado() -> None:
    """Inicializa la información que vive solo durante esta sesión de Streamlit."""
    st.session_state.setdefault("sesion", Sesion())
    st.session_state.setdefault("error", None)
    st.session_state.setdefault("mensaje_exito", None)


def clave_inicial() -> str:
    """Clave del entorno o de los secretos de Streamlit; nunca se guarda en el repositorio."""
    clave = os.environ.get("GOOGLE_API_KEY", "")
    if not clave:
        try:
            clave = st.secrets.get("GOOGLE_API_KEY", "")
        except StreamlitSecretNotFoundError:  # Sin fichero de secretos (o mal escrito).
            clave = ""
    return clave


def fallar(error: Exception) -> NoReturn:
    """Muestra el error tras recargar; la última versión válida no se ha tocado."""
    st.session_state.error = explicar_error(error)
    st.rerun()


def terminar(mensaje: str) -> NoReturn:
    st.session_state.mensaje_exito = mensaje
    st.rerun()


iniciar_estado()
sesion: Sesion = st.session_state.sesion

# --- Barra lateral: configuración -------------------------------------------------
with st.sidebar:
    # Arriba del todo: así se comprueba de un vistazo qué versión está desplegada.
    st.caption(f"SpecLab v{VERSION}")
    st.header("Configuración")
    api_key = st.text_input(
        "Google API key", value=clave_inicial(), type="password", help="No se guarda: solo vive en esta sesión."
    ).strip()
    modelo = st.selectbox("Modelo", MODELOS)
    temperatura = st.slider("Temperatura", 0.0, 1.0, TEMPERATURE, 0.1)

    st.divider()
    if base_disponible():
        st.success("Base documental lista", icon=Icono.BASE_LISTA)
    else:
        st.warning("No hay base documental. Indexa el corpus.", icon=Icono.AVISO)
    if st.button("Indexar corpus", icon=Icono.INDEXAR, disabled=not api_key):
        try:
            with st.spinner(f"Indexando el corpus ({len(listar_markdown())} documentos)…"):
                total = indexar(api_key)
        except Exception as error:
            fallar(error)
        terminar(f"Corpus indexado: {total} documentos.")

    st.divider()
    if st.button("Nueva sesión", icon=Icono.NUEVA_SESION):
        for clave in list(st.session_state.keys()):
            del st.session_state[clave]
        st.rerun()

llm = ChatGoogleGenerativeAI(model=modelo, google_api_key=api_key, temperature=float(temperatura)) if api_key else None

# --- Mensajes de estado -----------------------------------------------------------
if st.session_state.mensaje_exito:
    st.success(st.session_state.mensaje_exito)
    st.session_state.mensaje_exito = None
if st.session_state.error:
    st.error(st.session_state.error)
    st.session_state.error = None
if llm is None:
    st.info("Introduce tu Google API key en la barra lateral para empezar.")

# --- Entrada del usuario (la conversación NUNCA consulta el RAG) -------------------
pregunta = st.chat_input("Escribe aquí…", disabled=llm is None)
if pregunta and llm is not None:
    try:
        with st.spinner("Pensando…"):
            respuesta = responder_conversacion(pregunta, a_historial(sesion.turnos()), sesion.fase, llm)
    except Exception as error:
        fallar(error)
    sesion.registrar_turno(pregunta, respuesta)
    st.rerun()

# --- Acciones de generación -------------------------------------------------------
columnas = st.columns(3)
generar_prd_click = columnas[0].button(
    "Actualizar PRD" if sesion.prd else "Generar PRD",
    icon=Icono.PRD,
    disabled=llm is None or not sesion.hay_descripcion_producto,
    width="stretch",
)
generar_doc_click = columnas[1].button(
    "Actualizar documento técnico" if sesion.documento_tecnico else "Generar documento técnico",
    icon=Icono.DOCUMENTO_TECNICO,
    disabled=llm is None or sesion.prd is None,
    width="stretch",
)
if sesion.fase == Fase.TECNICA and columnas[2].button(
    "Corregir el producto",
    icon=Icono.CORREGIR,
    width="stretch",
    help="Vuelve a la fase de producto sin perder los documentos.",
):
    sesion.volver_a_producto()
    st.rerun()

# Los assert van fuera del try: un botón activo sin lo que necesita es un error de programación y debe verse.
if generar_prd_click:
    assert llm is not None, "«Generar PRD» activo sin clave"
    try:
        with st.spinner("Generando el PRD…"):
            prd = generar_prd(a_historial(sesion.turnos(Fase.PRODUCTO)), llm)
            sesion.aplicar_prd(prd)
    except Exception as error:
        fallar(error)
    terminar("PRD generado.")

if generar_doc_click:
    assert llm is not None, "«Generar documento técnico» activo sin clave"
    assert sesion.prd_markdown is not None, "«Generar documento técnico» activo sin PRD"
    try:
        with st.spinner("Consultando el corpus y generando el documento técnico…"):
            # Única activación del RAG: solo al generar o actualizar el documento técnico.
            recuperados = recuperar_contexto_tecnico(
                sesion.prd_markdown, sesion.preferencias, crear_recuperador(api_key)
            )
            documento = generar_documento_tecnico(sesion.prd_markdown, sesion.preferencias, recuperados, llm)
            sesion.aplicar_documento_tecnico(documento, recuperados)
    except Exception as error:
        fallar(error)
    terminar("Documento técnico generado.")

# --- Presentación -----------------------------------------------------------------
pestaña_chat, pestaña_prd, pestaña_doc = st.tabs(["Conversación", "PRD", "Documento técnico"])

with pestaña_chat:
    nombre_fase = TITULOS_FASE[sesion.fase].lower()
    st.caption(f"Fase actual: **{nombre_fase}**")
    for mensaje in sesion.mensajes:
        with st.chat_message(mensaje.rol.value):
            st.markdown(mensaje.contenido)

with pestaña_prd:
    if sesion.prd_markdown is None:
        st.info("Aún no hay PRD. Aclara tu idea en la conversación y pulsa «Generar PRD».")
    else:
        assert sesion.historias_csv is not None, "Hay PRD pero no CSV: aplicar_prd guarda los dos a la vez"
        if sesion.prd_pendiente:
            st.warning("Hay correcciones posteriores a este PRD. Pulsa «Actualizar PRD».")
        st.markdown(sesion.prd_markdown)
        izquierda, derecha = st.columns(2)
        izquierda.download_button(
            f"Descargar {FICHERO_PRD}",
            sesion.prd_markdown,
            FICHERO_PRD,
            "text/markdown",
            icon=Icono.DESCARGAR,
            width="stretch",
        )
        derecha.download_button(
            "Historias para Jira (CSV)",
            sesion.historias_csv,
            FICHERO_HISTORIAS,
            "text/csv",
            icon=Icono.TABLA,
            width="stretch",
        )

with pestaña_doc:
    if sesion.documento_tecnico_markdown is None:
        siguiente_paso = "Genera primero el PRD." if sesion.prd is None else "Pulsa «Generar documento técnico»."
        st.info(f"Aún no hay documento técnico. {siguiente_paso}")
    else:
        if sesion.documento_tecnico_pendiente:
            st.warning(parrafo("""
                    El documento técnico está desactualizado respecto al PRD o a tus preferencias.
                    Pulsa «Actualizar documento técnico».
                """))
        st.markdown(sesion.documento_tecnico_markdown)
        st.download_button(
            f"Descargar {FICHERO_DOCUMENTO_TECNICO}",
            sesion.documento_tecnico_markdown,
            FICHERO_DOCUMENTO_TECNICO,
            "text/markdown",
            icon=Icono.DESCARGAR,
        )
        with st.expander(f"Documentos recuperados del corpus ({len(sesion.fuentes_recuperadas)})"):
            for fuente in sesion.fuentes_recuperadas:
                st.markdown(f"**`{fuente.fuente}`**")
                st.caption(fuente.extracto + "…")
