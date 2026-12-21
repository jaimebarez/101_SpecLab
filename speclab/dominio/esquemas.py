"""Estructuras de los dos documentos que genera SpecLab.

Las clases internas describen sus elementos. Los campos son obligatorios y las listas con
`min_length=1` no pueden venir vacías; Gemini recibe ese límite como parte del esquema.
Pydantic no comprueba la corrección del contenido generado.
"""

from typing import Literal

from pydantic import BaseModel, Field

from speclab.texto import parrafo


class PRD(BaseModel):
    """Documento de requisitos del producto."""

    class CasoUso(BaseModel):
        identificador: str
        nombre: str
        actor: str
        descripcion: str

    class HistoriaUsuario(BaseModel):
        identificador: str
        titulo: str
        caso_uso_asociado: str
        enunciado: str
        criterios_aceptacion: list[str] = Field(min_length=1)

    introduccion: str
    objetivos: list[str] = Field(min_length=1)
    casos_uso: list[CasoUso] = Field(min_length=1)
    historias_usuario: list[HistoriaUsuario] = Field(min_length=1)


class DocumentoTecnico(BaseModel):
    """Tecnologías y criterios de desarrollo propuestos para el producto."""

    class TecnologiaSeleccionada(BaseModel):
        nombre: str
        funcion: str
        justificacion: str
        estado: Literal["confirmada", "recomendada", "pendiente"] = Field(
            description=parrafo("""
                confirmada: la ha pedido el usuario; recomendada: la propone SpecLab; pendiente: falta decidirla
            """)
        )

    class FuenteTecnica(BaseModel):
        fuente: str
        uso: str

    contexto_restricciones: str
    tecnologias: list[TecnologiaSeleccionada] = Field(min_length=1)
    organizacion_integracion: str
    reglas_desarrollo: list[str] = Field(min_length=1)
    fuentes: list[FuenteTecnica]
    decisiones_pendientes: list[str]
