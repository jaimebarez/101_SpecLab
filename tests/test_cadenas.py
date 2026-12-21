"""Cadenas: historial, contexto, validación, salida estructurada y conversación."""

import pytest
from langchain_core.exceptions import ModelRateLimitError
from langchain_core.language_models import FakeListChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from dobles import ModeloEstructuradoFalso, ModeloRegistrador, doc, documento_valido, prd_valido
from speclab.dominio.esquemas import PRD, DocumentoTecnico
from speclab.dominio.tipos import Fase, Rol
from speclab.generacion import cadenas
from speclab.generacion.cadenas import (
    REINTENTOS,
    SIN_CONTEXTO,
    SIN_PREFERENCIAS,
    SalidaInvalida,
    _invocar_estructurado,
    a_historial,
    conservar_fuentes_recuperadas,
    formatear_contexto,
    generar_documento_tecnico,
    generar_prd,
    responder_conversacion,
    validar_prd,
)
from speclab.generacion.prompts import PRD_PROMPT
from speclab.sesion import Sesion


# --- a_historial ------------------------------------------------------------------
def test_a_historial_quita_mensajes_del_asistente_iniciales():
    historial = a_historial(
        [
            ("assistant", "Hola"),
            ("assistant", "¿Qué quieres?"),
            ("user", "Una app"),
            ("assistant", "¿Para quién?"),
            ("user", "Para equipos"),
        ]
    )
    assert [type(m) for m in historial] == [HumanMessage, AIMessage, HumanMessage]
    assert [m.content for m in historial] == ["Una app", "¿Para quién?", "Para equipos"]


def test_a_historial_vacio_o_solo_saludo():
    assert a_historial([]) == []
    assert a_historial([("assistant", "Hola")]) == []


def test_a_historial_acepta_roles_enum_y_turnos_de_la_sesion():
    assert [m.content for m in a_historial([(Rol.USUARIO, "a"), (Rol.ASISTENTE, "b")])] == ["a", "b"]
    s = Sesion()
    s.registrar_turno("Quiero una app", "¿Para quién?")
    historial = a_historial(s.turnos())
    assert [type(m) for m in historial] == [HumanMessage, AIMessage]


# --- formatear_contexto ------------------------------------------------------------
def test_formatear_contexto():
    texto = formatear_contexto([doc("a/uno.md", "Primero"), doc(None, "Segundo")])
    assert texto == ("[Documento 1] Fuente: a/uno.md\nPrimero\n\n[Documento 2] Fuente: desconocida\nSegundo")
    assert formatear_contexto([]) == ""


# --- validar_prd --------------------------------------------------------------------
def test_validar_prd_valido():
    validar_prd(prd_valido())


@pytest.mark.parametrize(
    "cambios, mensaje",
    [
        ({"introduccion": "   "}, "introducción u objetivos"),
        ({"objetivos": []}, "introducción u objetivos"),
        ({"casos_uso": []}, "casos de uso o historias"),
        ({"historias_usuario": []}, "casos de uso o historias"),
    ],
)
def test_validar_prd_bloques_vacios(cambios, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        validar_prd(prd_valido(**cambios))


def test_validar_prd_caso_de_uso_inexistente():
    prd = prd_valido()
    prd.historias_usuario[1].caso_uso_asociado = "CU-99"
    with pytest.raises(ValueError, match=r"HU-02 cita un caso de uso inexistente \(CU-99\)"):
        validar_prd(prd)


def test_validar_prd_sin_criterios():
    prd = prd_valido()
    prd.historias_usuario[0].criterios_aceptacion = []
    with pytest.raises(ValueError, match="HU-01 no tiene criterios"):
        validar_prd(prd)


# --- conservar_fuentes_recuperadas --------------------------------------------------
def test_conservar_fuentes_recuperadas_filtra_y_no_modifica_el_original():
    documento = documento_valido()
    resultado = conservar_fuentes_recuperadas(documento, [doc("backend/fastapi.md"), doc(None)])
    assert [f.fuente for f in resultado.fuentes] == ["backend/fastapi.md"]
    assert [f.fuente for f in documento.fuentes] == ["backend/fastapi.md", "inventada.md"]
    assert resultado.tecnologias == documento.tecnologias


def test_conservar_fuentes_sin_recuperados():
    assert conservar_fuentes_recuperadas(documento_valido(), []).fuentes == []


# --- _invocar_estructurado -----------------------------------------------------------
def _invocar(modelo, validar=validar_prd):
    return _invocar_estructurado(PRD_PROMPT, {"historial": [HumanMessage("Una app")]}, PRD, modelo, validar)


def test_invocar_estructurado_salida_valida():
    prd = prd_valido()
    modelo = ModeloEstructuradoFalso([prd])
    assert _invocar(modelo) == prd
    assert modelo.llamadas == 1
    assert modelo.esquemas == [PRD]


def test_invocar_estructurado_convierte_diccionario():
    modelo = ModeloEstructuradoFalso([prd_valido().model_dump()])
    resultado = _invocar(modelo)
    assert isinstance(resultado, PRD) and resultado == prd_valido()


@pytest.mark.parametrize(
    "invalida",
    [
        None,  # Sin datos estructurados.
        {"introduccion": "solo esto"},  # No cumple el esquema (ValidationError).
        prd_valido(objetivos=[]),  # Cumple el esquema pero es incoherente.
    ],
)
def test_invocar_estructurado_reintenta_tras_salida_invalida(invalida):
    prd = prd_valido()
    modelo = ModeloEstructuradoFalso([invalida, prd])
    assert _invocar(modelo) == prd
    assert modelo.llamadas == 2


def test_invocar_estructurado_agota_reintentos():
    modelo = ModeloEstructuradoFalso([None] * (REINTENTOS + 1))
    with pytest.raises(SalidaInvalida, match="no devolvió ningún dato estructurado"):
        _invocar(modelo)
    assert modelo.llamadas == REINTENTOS + 1


def test_invocar_estructurado_no_oculta_errores_del_proveedor():
    """Un error del proveedor no es una salida inválida: se propaga sin reintentar."""
    modelo = ModeloEstructuradoFalso([ModelRateLimitError("429"), prd_valido()])
    with pytest.raises(ModelRateLimitError):
        _invocar(modelo)
    assert modelo.llamadas == 1


def test_generar_prd_usa_el_historial():
    modelo = ModeloEstructuradoFalso([prd_valido()])
    generar_prd([HumanMessage("Quiero una app de tareas")], modelo)
    textos = [m.content for m in modelo.mensajes[0]]
    assert "Quiero una app de tareas" in textos


def test_generar_documento_tecnico_entradas_y_fuentes():
    modelo = ModeloEstructuradoFalso([documento_valido()])
    resultado = generar_documento_tecnico("# PRD\nApp", "", [doc("backend/fastapi.md", "FastAPI es ligera")], modelo)
    assert isinstance(resultado, DocumentoTecnico)
    assert [f.fuente for f in resultado.fuentes] == ["backend/fastapi.md"]
    humano = modelo.mensajes[0][-1].content
    assert "# PRD\nApp" in humano
    assert SIN_PREFERENCIAS in humano
    assert "[Documento 1] Fuente: backend/fastapi.md\nFastAPI es ligera" in humano


def test_generar_documento_tecnico_sin_contexto_ni_tecnologias():
    modelo = ModeloEstructuradoFalso([documento_valido(tecnologias=[])] * 2)
    with pytest.raises(SalidaInvalida, match="no propone tecnologías"):
        generar_documento_tecnico("# PRD", "- Python", [], modelo)
    humano = modelo.mensajes[0][-1].content
    assert SIN_CONTEXTO in humano and "- Python" in humano


# --- responder_conversacion ----------------------------------------------------------
def test_responder_conversacion_devuelve_texto_del_modelo():
    modelo = FakeListChatModel(responses=["¿Para quién es la app?"])
    assert responder_conversacion("Hola", [], Fase.PRODUCTO, modelo) == "¿Para quién es la app?"


@pytest.mark.parametrize(
    "fase, esperado, ausente",
    [
        (Fase.PRODUCTO, "fase de definición del producto", "El PRD ya está definido"),
        (Fase.TECNICA, "El PRD ya está definido", "fase de definición del producto"),
        ("tecnica", "El PRD ya está definido", "fase de definición del producto"),
    ],
)
def test_responder_conversacion_elige_prompt_por_fase(fase, esperado, ausente):
    modelo = ModeloRegistrador("ok")
    historial = [HumanMessage("Una app"), AIMessage("¿Para quién?")]
    assert responder_conversacion("Para equipos", historial, fase, modelo.runnable) == "ok"
    mensajes = modelo.mensajes[0]
    assert isinstance(mensajes[0], SystemMessage)
    assert esperado in mensajes[0].content and ausente not in mensajes[0].content
    assert [m.content for m in mensajes[1:]] == ["Una app", "¿Para quién?", "Para equipos"]


def test_prompts_de_conversacion_cubren_todas_las_fases():
    assert set(cadenas.PROMPTS_CONVERSACION) == set(Fase)


@pytest.mark.parametrize("nombre", ["PRD_PROMPT", "DOCUMENTO_TECNICO_PROMPT"])
def test_los_prompts_de_documentos_piden_ortografia_con_tildes(nombre):
    """Sin esta instrucción, Gemini llegó a generar el PRD sin tildes ni eñes."""
    from speclab.generacion import prompts

    sistema = getattr(prompts, nombre).messages[0].prompt.template
    assert "español de España" in sistema
    assert "ortografía correcta" in sistema and "tildes" in sistema


@pytest.mark.parametrize("nombre", ["CONVERSACION_PRODUCTO_PROMPT", "CONVERSACION_TECNICA_PROMPT"])
def test_los_prompts_de_conversacion_resumen_lo_confirmado_y_lo_pendiente(nombre):
    """El enunciado pide señalar lo que sigue sin definirse, sin presentarlo como decidido."""
    from speclab.generacion import prompts

    sistema = getattr(prompts, nombre).messages[0].prompt.template
    assert "«Confirmado»" in sistema and "«Pendiente»" in sistema
    assert "sin presentarlo como decidido" in sistema
