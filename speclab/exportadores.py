"""Exportaciones deterministas desde datos validados: no requieren un LLM."""

import csv
import io

from speclab.dominio.tipos import ROTULOS_ROL, TITULOS_FASE, Fase, Rol

# Nombres de los ficheros que se descargan (y de los del ejemplo que genera scripts/generar_ejemplo.py).
FICHERO_PRD = "PRD.md"
FICHERO_DOCUMENTO_TECNICO = "docu_tech.md"
FICHERO_HISTORIAS = "historias_usuario.csv"


def _celda(texto: str) -> str:
    """Evita que saltos de línea o barras rompan una tabla Markdown."""
    return str(texto).replace("|", "\\|").replace("\n", " ").strip()


def prd_a_markdown(prd) -> str:
    lineas = [
        "# PRD",
        "",
        "## 1. Introducción",
        "",
        prd.introduccion.strip(),
        "",
        "## 2. Objetivos de la aplicación",
        "",
    ]
    lineas += [f"- {objetivo}" for objetivo in prd.objetivos]

    lineas += ["", "## 3. Casos de uso", "", "| Identificador | Nombre | Actor | Descripción |", "|---|---|---|---|"]
    for caso in prd.casos_uso:
        lineas.append(
            f"| {_celda(caso.identificador)} | {_celda(caso.nombre)} | "
            f"{_celda(caso.actor)} | {_celda(caso.descripcion)} |"
        )

    lineas += ["", "## 4. Historias de usuario"]
    for historia in prd.historias_usuario:
        lineas += [
            "",
            f"### {historia.identificador}. {historia.titulo}",
            "",
            f"**Caso de uso asociado:** {historia.caso_uso_asociado}.",
            "",
            historia.enunciado.strip(),
            "",
            "**Criterios de aceptación**",
            "",
        ]
        lineas += [f"- {criterio}" for criterio in historia.criterios_aceptacion]
    return "\n".join(lineas) + "\n"


def documento_tecnico_a_markdown(documento) -> str:
    lineas = [
        "# Documento técnico",
        "",
        "## 1. Contexto y restricciones",
        "",
        documento.contexto_restricciones.strip(),
        "",
        "## 2. Tecnologías seleccionadas",
    ]
    for tecnologia in documento.tecnologias:
        lineas += [
            "",
            f"### {tecnologia.nombre}",
            "",
            f"**Estado:** {tecnologia.estado}.",
            "",
            f"**Función:** {tecnologia.funcion}",
            "",
            f"**Justificación:** {tecnologia.justificacion}",
        ]

    lineas += [
        "",
        "## 3. Organización e integración",
        "",
        documento.organizacion_integracion.strip(),
        "",
        "## 4. Reglas de desarrollo",
        "",
    ]
    lineas += [f"- {regla}" for regla in documento.reglas_desarrollo]

    lineas += ["", "## 5. Fuentes utilizadas", ""]
    if documento.fuentes:
        lineas += [f"- `{fuente.fuente}`: {fuente.uso}" for fuente in documento.fuentes]
    else:
        lineas.append("- No se ha utilizado ninguna fuente del corpus.")

    lineas += ["", "## 6. Decisiones pendientes", ""]
    if documento.decisiones_pendientes:
        lineas += [f"- {decision}" for decision in documento.decisiones_pendientes]
    else:
        lineas.append("- Ninguna.")
    return "\n".join(lineas) + "\n"


def historias_a_csv(prd) -> str:
    """Historias de usuario en CSV para importar en Jira (CSV Importer).

    Mapeo de campos: Summary ← «ID. título»; Issue Type ← Story;
    Description ← enunciado + caso de uso + criterios; Labels ← speclab.
    """
    salida = io.StringIO()
    escritor = csv.writer(salida, lineterminator="\n")
    escritor.writerow(["Summary", "Issue Type", "Description", "Labels"])
    for historia in prd.historias_usuario:
        criterios = "\n".join(f"- {criterio}" for criterio in historia.criterios_aceptacion)
        descripcion = (
            f"{historia.enunciado.strip()}\n\n"
            f"Caso de uso: {historia.caso_uso_asociado}\n\n"
            f"Criterios de aceptación:\n{criterios}"
        )
        escritor.writerow([f"{historia.identificador}. {historia.titulo}", "Story", descripcion, "speclab"])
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
