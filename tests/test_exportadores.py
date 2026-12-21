"""Exportaciones deterministas a Markdown y CSV para Jira."""

import csv
import io
from types import SimpleNamespace

import pytest
from jinja2 import UndefinedError

from dobles import documento_valido, prd_valido
from speclab.exportadores import documento_tecnico_a_markdown, historias_a_csv, prd_a_markdown


def test_prd_a_markdown():
    md = prd_a_markdown(prd_valido())
    for titulo in [
        "# PRD",
        "## 1. Introducción",
        "## 2. Objetivos de la aplicación",
        "## 3. Casos de uso",
        "## 4. Historias de usuario",
        "### HU-01. Alta de tareas",
        "### HU-02. Panel",
    ]:
        assert f"\n{titulo}\n" in f"\n{md}"
    assert "- Organizar tareas" in md
    # La barra y el salto de línea no rompen la tabla.
    assert "| CU-01 | Crear tarea | Usuario | El usuario crea una tarea \\| con barra y salto |" in md
    assert "**Caso de uso asociado:** CU-01." in md
    assert "- La tarea se guarda" in md
    assert md.endswith("\n")


def test_documento_tecnico_a_markdown():
    md = documento_tecnico_a_markdown(documento_valido())
    for titulo in [
        "# Documento técnico",
        "## 1. Contexto y restricciones",
        "## 2. Tecnologías seleccionadas",
        "### FastAPI",
        "## 3. Organización e integración",
        "## 4. Reglas de desarrollo",
        "## 5. Fuentes utilizadas",
        "## 6. Decisiones pendientes",
    ]:
        assert f"\n{titulo}\n" in f"\n{md}"
    assert "**Estado:** recomendada." in md
    assert "- `backend/fastapi.md`: Elección del backend" in md
    assert "- Base de datos" in md


def test_documento_tecnico_sin_fuentes_ni_decisiones():
    md = documento_tecnico_a_markdown(documento_valido(fuentes=[], decisiones_pendientes=[]))
    assert "- No se ha utilizado ninguna fuente del corpus." in md
    assert "## 6. Decisiones pendientes\n\n- Ninguna." in md


@pytest.mark.parametrize(
    "exportar, valido, campo",
    [
        (prd_a_markdown, prd_valido, "introduccion"),
        (prd_a_markdown, prd_valido, "objetivos"),
        (documento_tecnico_a_markdown, documento_valido, "organizacion_integracion"),
        (documento_tecnico_a_markdown, documento_valido, "fuentes"),
    ],
)
def test_un_campo_que_no_existe_da_error_y_no_sale_vacio(exportar, valido, campo):
    datos = dict(valido())
    del datos[campo]
    with pytest.raises(UndefinedError, match=campo):
        exportar(SimpleNamespace(**datos))


def test_historias_a_csv_para_jira():
    texto = historias_a_csv(prd_valido())
    filas = list(csv.DictReader(io.StringIO(texto)))
    assert texto.splitlines()[0] == "Summary,Issue Type,Description,Labels"
    assert len(filas) == 2
    primera = filas[0]
    assert primera["Issue Type"] == "Story"
    assert primera["Labels"] == "speclab"
    assert primera["Description"] == (
        "Como usuario, quiero crear tareas, para organizarme.\n\n"
        "Caso de uso: CU-01\n\n"
        "Criterios de aceptación:\n- La tarea se guarda\n- Aparece en la lista"
    )
    assert [f["Summary"] for f in filas] == ["HU-01. Alta de tareas", "HU-02. Panel"]


def test_csv_escapa_comas_y_comillas():
    prd = prd_valido()
    prd.historias_usuario[0].titulo = 'Alta, con "comillas"'
    filas = list(csv.DictReader(io.StringIO(historias_a_csv(prd))))
    assert filas[0]["Summary"] == 'HU-01. Alta, con "comillas"'


def test_conversacion_a_markdown_con_fases_y_citas():
    from speclab.exportadores import conversacion_a_markdown
    from speclab.sesion import Sesion

    sesion = Sesion()
    sesion.registrar_turno("Quiero una app\n\ncon dos párrafos", "¿Para quién?")
    sesion.aplicar_prd(prd_valido())
    texto = conversacion_a_markdown(sesion.mensajes, "Ejemplo")
    assert texto.startswith("# Ejemplo\n\n## Definición del producto\n\n> **🤖 SpecLab**\n>\n> Soy SpecLab")
    assert "> **👤 Usuario**\n>\n> Quiero una app\n>\n> con dos párrafos" in texto
    assert texto.count("## ") == 2 and "## Preferencias técnicas\n\n> **🤖 SpecLab**\n>\n> He generado el PRD" in texto
