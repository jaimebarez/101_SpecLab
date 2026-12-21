"""Exportaciones deterministas desde datos validados: no requieren un LLM."""

import csv
import io
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from speclab.dominio.tipos import ROTULOS_ROL, TITULOS_FASE, Fase, Rol

# Nombres de los ficheros que se descargan (y de los del ejemplo que genera scripts/generar_ejemplo.py).
FICHERO_PRD = "PRD.md"
FICHERO_DOCUMENTO_TECNICO = "docu_tech.md"
FICHERO_HISTORIAS = "historias_usuario.csv"

COLUMNAS_JIRA = ["Summary", "Issue Type", "Description", "Labels"]


def _celda(texto: str) -> str:
    """Evita que saltos de línea o barras rompan una tabla Markdown."""
    return str(texto).replace("|", "\\|").replace("\n", " ").strip()


# StrictUndefined: un campo mal escrito en una plantilla lanza un error en vez de salir vacío.
_entorno = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "plantillas"),
    undefined=StrictUndefined,
    trim_blocks=True,  # Las líneas de {% … %} no dejan líneas en blanco.
    keep_trailing_newline=True,
)
_entorno.filters["celda"] = _celda
# Se cargan al importar: si falta una plantilla o tiene un error de sintaxis, la aplicación no arranca.
_PLANTILLA_PRD = _entorno.get_template("prd.md.jinja")
_PLANTILLA_DOCUMENTO_TECNICO = _entorno.get_template("documento_tecnico.md.jinja")


def prd_a_markdown(prd) -> str:
    return _PLANTILLA_PRD.render(prd=prd)


def documento_tecnico_a_markdown(documento) -> str:
    return _PLANTILLA_DOCUMENTO_TECNICO.render(documento=documento)


def historias_a_csv(prd) -> str:
    """Historias de usuario en CSV para importar en Jira (CSV Importer)."""
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, COLUMNAS_JIRA, lineterminator="\n")
    escritor.writeheader()
    for historia in prd.historias_usuario:
        criterios = "\n".join(f"- {criterio}" for criterio in historia.criterios_aceptacion)
        descripcion = (
            f"{historia.enunciado.strip()}\n\n"
            f"Caso de uso: {historia.caso_uso_asociado}\n\n"
            f"Criterios de aceptación:\n{criterios}"
        )
        escritor.writerow(
            {
                "Summary": f"{historia.identificador}. {historia.titulo}",
                "Issue Type": "Story",
                "Description": descripcion,
                "Labels": "speclab",
            }
        )
    return salida.getvalue()


def conversacion_a_markdown(mensajes, titulo: str = "Conversación con SpecLab") -> str:
    """Convierte la conversación (objetos con rol, contenido y fase) a Markdown con citas.

    Cada mensaje es una cita con su rol; un encabezado marca cada cambio de fase.
    """
    partes, fase_actual = [f"# {titulo}"], None
    for mensaje in mensajes:
        fase, rol = Fase(mensaje.fase), Rol(mensaje.rol)
        if fase != fase_actual:
            partes.append(f"## {TITULOS_FASE[fase]}")
            fase_actual = fase
        cuerpo = "\n".join(f"> {linea}" if linea.strip() else ">" for linea in mensaje.contenido.strip().splitlines())
        partes.append(f"> **{ROTULOS_ROL[rol]}**\n>\n{cuerpo}")
    return "\n\n".join(partes) + "\n"
