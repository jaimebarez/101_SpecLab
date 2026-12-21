"""Texto largo escrito en varias líneas sangradas."""

from inspect import cleandoc


def parrafo(texto: str) -> str:
    """Un párrafo escrito en varias líneas sangradas, unido con espacios (sin la sangría ni las líneas vacías)."""
    return cleandoc(texto).replace("\n", " ")
