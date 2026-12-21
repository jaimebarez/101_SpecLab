"""Valores compartidos por varias capas: fases de la conversación, roles y metadatos."""

from enum import StrEnum

METADATO_FUENTE = "source"  # Clave de metadatos con la ruta del documento dentro del corpus.
FUENTE_DESCONOCIDA = "desconocida"  # Si un documento no trae esa clave.


class Fase(StrEnum):
    PRODUCTO = "producto"
    TECNICA = "tecnica"


class Rol(StrEnum):
    USUARIO = "user"
    ASISTENTE = "assistant"


TITULOS_FASE = {Fase.PRODUCTO: "Definición del producto", Fase.TECNICA: "Preferencias técnicas"}
ROTULOS_ROL = {Rol.ASISTENTE: "🤖 SpecLab", Rol.USUARIO: "👤 Usuario"}
