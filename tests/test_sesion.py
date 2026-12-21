"""Transiciones de la sesión y marcas de documentos pendientes."""

import pytest

from dobles import doc, documento_valido, prd_valido
from speclab import sesion as modulo_sesion
from speclab.dominio.tipos import Fase, Rol
from speclab.exportadores import documento_tecnico_a_markdown, historias_a_csv, prd_a_markdown
from speclab.sesion import (
    AVISO_DOCUMENTO_GENERADO,
    AVISO_PRD_GENERADO,
    AVISO_VUELTA_PRODUCTO,
    LONGITUD_EXTRACTO,
    SALUDO,
    FuenteRecuperada,
    Sesion,
)


def sesion_con_prd() -> Sesion:
    s = Sesion()
    s.registrar_turno("Quiero una app de tareas", "¿Para quién?")
    s.aplicar_prd(prd_valido())
    return s


def sesion_con_documentos() -> Sesion:
    s = sesion_con_prd()
    s.registrar_turno("Usaremos Python", "¿Dónde se despliega?")
    s.aplicar_documento_tecnico(documento_valido(), [doc("backend/fastapi.md")])
    return s


def test_estado_inicial():
    s = Sesion()
    assert s.fase == Fase.PRODUCTO
    assert [(m.rol, m.contenido, m.fase) for m in s.mensajes] == [(Rol.ASISTENTE, SALUDO, Fase.PRODUCTO)]
    assert s.prd is None and s.documento_tecnico is None
    assert not s.prd_pendiente and not s.documento_tecnico_pendiente
    assert not s.hay_descripcion_producto
    assert s.preferencias == ""


def test_sesiones_independientes():
    """Los valores por defecto mutables no se comparten entre sesiones."""
    a, b = Sesion(), Sesion()
    a.registrar_turno("hola", "adiós")
    assert len(b.mensajes) == 1


def test_turno_de_producto_sin_prd_no_marca_nada():
    s = Sesion()
    s.registrar_turno("Quiero una app", "¿Para quién?")
    assert s.hay_descripcion_producto
    assert s.turnos() == [("assistant", SALUDO), ("user", "Quiero una app"), ("assistant", "¿Para quién?")]
    assert all(m.fase == Fase.PRODUCTO for m in s.mensajes)
    assert not s.prd_pendiente and s.preferencias_tecnicas == []


def test_aplicar_prd():
    s = Sesion()
    s.registrar_turno("Quiero una app", "¿Para quién?")
    prd = prd_valido()
    s.aplicar_prd(prd)
    assert s.prd == prd
    assert s.prd_markdown == prd_a_markdown(prd)
    assert s.historias_csv == historias_a_csv(prd)
    assert s.fase == Fase.TECNICA
    assert not s.prd_pendiente
    assert not s.documento_tecnico_pendiente  # No hay documento técnico todavía.
    assert s.mensajes[-1].contenido == AVISO_PRD_GENERADO
    assert s.mensajes[-1].fase == Fase.TECNICA


def test_turno_tecnico_guarda_preferencia_sin_documento():
    s = sesion_con_prd()
    s.registrar_turno("Usaremos Python", "¿Algo más?")
    s.registrar_turno("Despliegue en AWS", "Entendido")
    assert s.preferencias_tecnicas == ["Usaremos Python", "Despliegue en AWS"]
    assert s.preferencias == "- Usaremos Python\n- Despliegue en AWS"
    assert not s.documento_tecnico_pendiente
    assert not s.prd_pendiente
    assert s.mensajes[-1].fase == Fase.TECNICA


def test_aplicar_documento_tecnico():
    s = sesion_con_prd()
    documento = documento_valido()
    largo = "x" * (LONGITUD_EXTRACTO + 50)
    s.aplicar_documento_tecnico(documento, [doc("a.md", largo), doc(None, "corto")])
    assert s.documento_tecnico == documento
    assert s.documento_tecnico_markdown == documento_tecnico_a_markdown(documento)
    assert s.fuentes_recuperadas == [
        FuenteRecuperada("a.md", "x" * LONGITUD_EXTRACTO),
        FuenteRecuperada("desconocida", "corto"),
    ]
    assert not s.documento_tecnico_pendiente
    assert s.mensajes[-1].contenido == AVISO_DOCUMENTO_GENERADO


def test_correccion_tecnica_marca_documento_pendiente():
    s = sesion_con_documentos()
    s.registrar_turno("Mejor Django", "De acuerdo")
    assert s.documento_tecnico_pendiente
    assert not s.prd_pendiente
    assert s.preferencias_tecnicas[-1] == "Mejor Django"


def test_volver_a_producto_conserva_documentos():
    s = sesion_con_documentos()
    prd, documento = s.prd, s.documento_tecnico
    s.volver_a_producto()
    assert s.fase == Fase.PRODUCTO
    assert s.prd is prd and s.documento_tecnico is documento
    assert s.mensajes[-1].contenido == AVISO_VUELTA_PRODUCTO
    assert s.mensajes[-1].fase == Fase.PRODUCTO
    assert not s.prd_pendiente and not s.documento_tecnico_pendiente


def test_cadena_correccion_producto_actualizar_prd_documento_pendiente():
    """Corrección del producto → PRD pendiente → Actualizar PRD → documento técnico pendiente."""
    s = sesion_con_documentos()
    s.volver_a_producto()
    s.registrar_turno("Añade notificaciones", "Anotado")
    assert s.prd_pendiente
    assert not s.documento_tecnico_pendiente
    assert "Añade notificaciones" not in s.preferencias_tecnicas  # Es del producto.

    s.aplicar_prd(prd_valido(introduccion="Con notificaciones."))
    assert not s.prd_pendiente
    assert s.documento_tecnico_pendiente
    assert s.fase == Fase.TECNICA

    s.aplicar_documento_tecnico(documento_valido(), [])
    assert not s.documento_tecnico_pendiente
    assert s.fuentes_recuperadas == []


def test_turnos_por_fase():
    s = sesion_con_documentos()
    producto = s.turnos(Fase.PRODUCTO)
    tecnica = s.turnos(Fase.TECNICA)
    assert ("user", "Quiero una app de tareas") in producto
    assert ("user", "Usaremos Python") not in producto
    assert ("user", "Usaremos Python") in tecnica
    assert len(producto) + len(tecnica) == len(s.turnos())


def test_aplicar_prd_que_falla_no_deja_estado_a_medias(monkeypatch):
    s = sesion_con_documentos()
    antes = (s.prd, s.prd_markdown, s.historias_csv, s.fase, len(s.mensajes), s.documento_tecnico_pendiente)

    def fallar(_):
        raise RuntimeError("exportación rota")

    monkeypatch.setattr(modulo_sesion, "historias_a_csv", fallar)
    with pytest.raises(RuntimeError):
        s.aplicar_prd(prd_valido(introduccion="Nueva"))
    assert (s.prd, s.prd_markdown, s.historias_csv, s.fase, len(s.mensajes), s.documento_tecnico_pendiente) == antes


def test_aplicar_documento_que_falla_no_deja_estado_a_medias(monkeypatch):
    s = sesion_con_documentos()
    s.registrar_turno("Mejor Django", "De acuerdo")
    antes = (
        s.documento_tecnico,
        s.documento_tecnico_markdown,
        s.fuentes_recuperadas,
        len(s.mensajes),
        s.documento_tecnico_pendiente,
    )

    def fallar(_):
        raise RuntimeError("exportación rota")

    monkeypatch.setattr(modulo_sesion, "documento_tecnico_a_markdown", fallar)
    with pytest.raises(RuntimeError):
        s.aplicar_documento_tecnico(documento_valido(), [doc("otra.md")])
    assert (
        s.documento_tecnico,
        s.documento_tecnico_markdown,
        s.fuentes_recuperadas,
        len(s.mensajes),
        s.documento_tecnico_pendiente,
    ) == antes


def test_fase_y_rol_son_cadenas():
    """Los StrEnum se comparan como str (p. ej. con los valores de Streamlit o de las pruebas)."""
    assert Fase.PRODUCTO == "producto" and Fase.TECNICA == "tecnica"
    assert Rol.USUARIO == "user" and Rol.ASISTENTE == "assistant"
