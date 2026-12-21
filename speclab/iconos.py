"""Iconos de la interfaz, reunidos aquí para cambiarlos en un solo sitio."""

from enum import StrEnum


class Icono(StrEnum):
    """Cada nombre dice para qué se usa el icono; el valor es el que entiende Streamlit."""

    APP = "🐉"
    BASE_LISTA = ":material/database:"
    AVISO = ":material/warning:"
    INDEXAR = ":material/refresh:"
    NUEVA_SESION = ":material/restart_alt:"
    PRD = ":material/description:"
    DOCUMENTO_TECNICO = ":material/engineering:"
    CORREGIR = ":material/undo:"
    DESCARGAR = ":material/download:"
    TABLA = ":material/table:"
