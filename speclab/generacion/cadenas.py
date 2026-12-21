"""Cadenas de LangChain: conversación y generación estructurada de los dos documentos."""

from collections.abc import Callable, Iterable

from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ValidationError

from speclab.dominio.esquemas import PRD, DocumentoTecnico
from speclab.dominio.tipos import FUENTE_DESCONOCIDA, METADATO_FUENTE, Fase, Rol
from speclab.excepciones import SalidaInvalida
from speclab.generacion.prompts import (
    CONVERSACION_PRODUCTO_PROMPT,
    CONVERSACION_TECNICA_PROMPT,
    DOCUMENTO_TECNICO_PROMPT,
    PRD_PROMPT,
)

REINTENTOS = 1
MOTIVOS = {"too_short": "está vacía", "missing": "falta"}  # Errores de Pydantic más probables, en español.
SIN_PREFERENCIAS = "El usuario no ha expresado preferencias."
SIN_CONTEXTO = "No se ha recuperado documentación del corpus."

PROMPTS_CONVERSACION = {Fase.PRODUCTO: CONVERSACION_PRODUCTO_PROMPT, Fase.TECNICA: CONVERSACION_TECNICA_PROMPT}


# --- Entradas de las cadenas ------------------------------------------------------
def a_historial(turnos: Iterable[tuple[str, str]]) -> list[BaseMessage]:
    """Convierte (rol, contenido) en mensajes de LangChain, sin el saludo inicial.

    Gemini espera que la conversación empiece por un mensaje del usuario.
    """
    historial: list[BaseMessage] = []
    for rol, contenido in turnos:
        if not historial and rol != Rol.USUARIO:
            continue
        clase = HumanMessage if rol == Rol.USUARIO else AIMessage
        historial.append(clase(content=contenido))
    return historial


def formatear_contexto(documentos: list[Document]) -> str:
    """Numera los documentos e incluye su procedencia para el prompt."""
    return "\n\n".join(
        f"[Documento {numero}] Fuente: {doc.metadata.get(METADATO_FUENTE, FUENTE_DESCONOCIDA)}\n{doc.page_content}"
        for numero, doc in enumerate(documentos, start=1)
    )


# --- Conversación -----------------------------------------------------------------
def responder_conversacion(mensaje: str, historial: list[BaseMessage], fase: Fase, llm: BaseChatModel) -> str:
    """Ejecuta la cadena de conversación adecuada para la fase controlada por Python."""
    cadena = PROMPTS_CONVERSACION[Fase(fase)] | llm
    respuesta = cadena.invoke({"historial": historial, "mensaje": mensaje})
    return respuesta.text


# --- Generación estructurada --------------------------------------------------------
def _describir_error(error: Exception) -> str:
    """Motivo legible: con Pydantic, cada campo que falla y por qué; si no, la primera línea del error."""
    # El parser de LangChain envuelve el error de Pydantic en un OutputParserException.
    causa = error if isinstance(error, ValidationError) else error.__cause__
    if isinstance(causa, ValidationError):
        return "; ".join(
            f"{'.'.join(map(str, fallo['loc']))}: {MOTIVOS.get(fallo['type'], fallo['msg'])}"
            for fallo in causa.errors()
        )
    return str(error).splitlines()[0] if str(error) else repr(error)


def _invocar_estructurado[T: BaseModel](
    prompt: ChatPromptTemplate,
    entradas: dict,
    esquema: type[T],
    llm: BaseChatModel,
    validar: Callable[[T], None] | None = None,
) -> T:
    """Invoca una cadena con salida estructurada y valida el resultado.

    Convierte cualquier fallo (esquema, salida vacía o incoherencia) en SalidaInvalida,
    para que la aplicación pueda conservar la última versión válida.
    """
    cadena = prompt | llm.with_structured_output(esquema)
    ultimo_error = "sin detalle"
    for _ in range(REINTENTOS + 1):
        try:
            resultado = cadena.invoke(entradas)
            if resultado is None:
                raise ValueError("el modelo no devolvió ningún dato estructurado")
            if not isinstance(resultado, esquema):
                resultado = esquema.model_validate(resultado)
            if validar:
                validar(resultado)
            return resultado
        except (ValidationError, ValueError) as error:
            ultimo_error = _describir_error(error)
    raise SalidaInvalida(f"La salida del modelo no es válida ({ultimo_error}).")


def validar_prd(prd: PRD) -> None:
    """Coherencia que Pydantic no comprueba: introducción con texto y referencias válidas."""
    if not prd.introduccion.strip():
        raise ValueError("el PRD no tiene introducción")
    casos = {caso.identificador for caso in prd.casos_uso}
    for historia in prd.historias_usuario:
        if historia.caso_uso_asociado not in casos:
            raise ValueError(f"{historia.identificador} cita un caso de uso inexistente ({historia.caso_uso_asociado})")


def conservar_fuentes_recuperadas(documento: DocumentoTecnico, recuperados: list[Document]) -> DocumentoTecnico:
    """Copia del documento sin las fuentes que no estén entre las recuperadas."""
    validas = {d.metadata.get(METADATO_FUENTE) for d in recuperados}
    return documento.model_copy(update={"fuentes": [f for f in documento.fuentes if f.fuente in validas]})


def generar_prd(historial: list[BaseMessage], llm: BaseChatModel) -> PRD:
    return _invocar_estructurado(PRD_PROMPT, {"historial": historial}, PRD, llm, validar_prd)


def generar_documento_tecnico(
    prd_markdown: str, preferencias: str, recuperados: list[Document], llm: BaseChatModel
) -> DocumentoTecnico:
    """Genera el documento técnico a partir del PRD, las preferencias y el corpus recuperado.

    Solo se conservan las fuentes que el modelo cite y estén entre las recuperadas.
    """
    documento = _invocar_estructurado(
        DOCUMENTO_TECNICO_PROMPT,
        {
            "prd": prd_markdown,
            "preferencias": preferencias or SIN_PREFERENCIAS,
            "contexto": formatear_contexto(recuperados) or SIN_CONTEXTO,
        },
        DocumentoTecnico,
        llm,
    )
    return conservar_fuentes_recuperadas(documento, recuperados)
