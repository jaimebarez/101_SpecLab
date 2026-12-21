"""Regenera el ejemplo de Ejemplo_conversacion/ con SpecLab real (Gemini y el RAG del corpus).

Reproduce la conversación y sigue el mismo flujo que la aplicación: turnos de producto →
«Generar PRD» → preferencias técnicas → «Generar documento técnico». El usuario escribe el primer
mensaje de cada fase (los de `mensajes_usuario.md`) y, después, un segundo Gemini hace de usuario:
responde a lo que SpecLab acaba de preguntar a partir de la ficha de ese fichero, así que la
conversación es coherente aunque las preguntas cambien de una ejecución a otra. Escribe, solo si
todo ha ido bien:

- Ejemplo_conversacion_SpecLab.md  (la conversación completa)
- PRD.md, docu_tech.md e historias_usuario.csv  (las descargas de la aplicación)

Usa GOOGLE_API_KEY (del entorno o de .env) y gasta unas 25 llamadas a la API. Trabaja sobre
una copia temporal de chroma_db/, así que no la modifica. Se lanza desde la raíz con
`uv run python -m scripts.generar_ejemplo`.
"""

import os
import shutil
import sys
import tempfile
from collections.abc import Sequence
from datetime import date
from inspect import cleandoc
from pathlib import Path

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from speclab import config
from speclab.conocimiento.rag import crear_recuperador, recuperar_contexto_tecnico
from speclab.dominio.tipos import METADATO_FUENTE, Fase, Rol
from speclab.errores import explicar_error
from speclab.exportadores import (
    FICHERO_DOCUMENTO_TECNICO,
    FICHERO_HISTORIAS,
    FICHERO_PRD,
    conversacion_a_markdown,
)
from speclab.generacion.cadenas import a_historial, generar_documento_tecnico, generar_prd, responder_conversacion
from speclab.sesion import Sesion
from speclab.texto import parrafo

CARPETA = config.DIRECTORIO / "Ejemplo_conversacion"

TITULO = "Ejemplo de conversación con SpecLab — compraventa de pisos"


TURNOS_PRODUCTO = 6  # mensajes del usuario en la fase de producto (el primero es el del fichero).
TURNOS_TECNICA = 5  # ídem en la fase técnica.

SECCIONES = ("Primer mensaje de producto", "Ficha del producto", "Primer mensaje técnico", "Ficha técnica")

USUARIO_SIMULADO = cleandoc("""
    Eres la persona que quiere crear una aplicación y habla con un asistente que le ayuda a definirla.
    Contesta SOLO a lo que el asistente acaba de preguntar, en español, en una o dos frases y con naturalidad.
    Apóyate en la ficha; si la pregunta no está cubierta, decide algo sencillo y coherente con ella.
    No hagas preguntas, no saludes y no repitas lo que el asistente acaba de decir.

    Ficha:
    {ficha}
""")


def leer_mensajes(archivo: Path = CARPETA / "mensajes_usuario.md") -> dict[str, str]:
    """Texto de cada sección `## …` del fichero, sin las líneas en blanco de los extremos."""
    secciones: dict[str, list[str]] = {}
    actual = None
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        if linea.startswith("## "):
            actual = linea[3:].strip()
            secciones[actual] = []
        elif actual is not None:
            secciones[actual].append(linea)
    textos = {nombre: "\n".join(lineas).strip() for nombre, lineas in secciones.items()}
    for nombre in SECCIONES:
        if not textos.get(nombre):
            raise ValueError(f"Falta la sección «{nombre}» en {archivo.name}")
    return textos


def respuesta_usuario(ficha: str, turnos: Sequence[tuple[str, str]], llm: BaseChatModel) -> str:
    """Lo que contestaría el usuario a la última pregunta del asistente, según la ficha."""
    mensajes: list[BaseMessage] = [SystemMessage(content=USUARIO_SIMULADO.format(ficha=ficha))]
    for rol, contenido in turnos:  # los papeles se invierten: el asistente es el interlocutor.
        clase = AIMessage if rol == Rol.USUARIO else HumanMessage
        mensajes.append(clase(content=contenido))
    return llm.invoke(mensajes).text.strip()


def main() -> int:
    clave = os.environ.get("GOOGLE_API_KEY", "").strip()
    if not clave:
        print("Falta GOOGLE_API_KEY (en el entorno o en .env).")
        return 1
    mensajes = leer_mensajes()
    temporal = tempfile.TemporaryDirectory()  # Se borra al terminar el proceso.
    copia = Path(temporal.name) / "chroma_db"
    shutil.copytree(config.CHROMA_DB_PATH, copia)
    config.CHROMA_DB_PATH = copia  # almacen la lee al llamar: no se toca la base original.

    llm = ChatGoogleGenerativeAI(model=config.MODELOS[0], google_api_key=clave, temperature=config.TEMPERATURE)
    # El usuario simulado es parte de la prueba, no de la app: temperatura 0 para que responda siempre igual
    # a la misma pregunta. El asistente usa la temperatura real de la aplicación.
    usuario = ChatGoogleGenerativeAI(model=config.MODELOS[0], google_api_key=clave, temperature=0)
    sesion = Sesion()

    def turno(texto: str) -> None:
        respuesta = responder_conversacion(texto, a_historial(sesion.turnos()), sesion.fase, llm)
        sesion.registrar_turno(texto, respuesta)
        print(f"  [{sesion.fase}] {texto[:60]}…")

    def conversar(primer_mensaje: str, ficha: str, turnos: int) -> None:
        turno(primer_mensaje)
        for _ in range(turnos - 1):
            turno(respuesta_usuario(ficha, sesion.turnos(sesion.fase), usuario))

    try:
        print("Conversación de producto:")
        conversar(mensajes["Primer mensaje de producto"], mensajes["Ficha del producto"], TURNOS_PRODUCTO)
        print("Generando el PRD…")
        sesion.aplicar_prd(generar_prd(a_historial(sesion.turnos(Fase.PRODUCTO)), llm))
        print("Preferencias técnicas:")
        conversar(mensajes["Primer mensaje técnico"], mensajes["Ficha técnica"], TURNOS_TECNICA)
        print("Consultando el corpus y generando el documento técnico…")
        assert sesion.prd_markdown is not None, "aplicar_prd no ha guardado el PRD"
        recuperados = recuperar_contexto_tecnico(sesion.prd_markdown, sesion.preferencias, crear_recuperador(clave))
        documento = generar_documento_tecnico(sesion.prd_markdown, sesion.preferencias, recuperados, llm)
        sesion.aplicar_documento_tecnico(documento, recuperados)
    except Exception as error:
        print(f"No se ha regenerado el ejemplo (los ficheros anteriores no cambian): {explicar_error(error)}")
        return 1

    nota = parrafo(f"""
        *Generado con SpecLab v{config.VERSION} ({config.MODELOS[0]}) el {date.today().isoformat()} con
        `uv run python -m scripts.generar_ejemplo`. El primer mensaje de cada fase y la ficha del usuario están en
        `mensajes_usuario.md`; las demás respuestas del usuario las genera un segundo Gemini y el resto, la
        aplicación.*
    """)
    conversacion = conversacion_a_markdown(sesion.mensajes, TITULO).replace(
        f"# {TITULO}\n", f"# {TITULO}\n\n{nota}\n", 1
    )
    salidas = {
        "Ejemplo_conversacion_SpecLab.md": conversacion,
        FICHERO_PRD: sesion.prd_markdown,
        FICHERO_DOCUMENTO_TECNICO: sesion.documento_tecnico_markdown,
        FICHERO_HISTORIAS: sesion.historias_csv,
    }
    for nombre, contenido in salidas.items():
        (CARPETA / nombre).write_text(contenido, encoding="utf-8", newline="")
        print(f"Escrito {nombre}")
    print(f"Fuentes del corpus recuperadas: {[d.metadata[METADATO_FUENTE] for d in recuperados]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
