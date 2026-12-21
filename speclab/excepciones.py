"""Excepciones propias de SpecLab, sin dependencias para que cualquier capa pueda usarlas."""


class SalidaInvalida(Exception):
    """El modelo no devolvió datos que cumplan el esquema o que sean coherentes."""


class BaseDocumentalNoDisponible(Exception):
    """La base vectorial no existe o está vacía: hay que ejecutar el indexador."""
