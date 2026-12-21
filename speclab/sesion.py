"""Estado de una sesión de SpecLab y sus transiciones, sin dependencia de Streamlit.

Aquí viven las reglas de fase y de documentos pendientes; app.py solo dibuja y llama.
"""

from dataclasses import dataclass, field

from langchain_core.documents import Document

from speclab.dominio.esquemas import PRD, DocumentoTecnico
from speclab.dominio.tipos import FUENTE_DESCONOCIDA, METADATO_FUENTE, Fase, Rol
from speclab.exportadores import documento_tecnico_a_markdown, historias_a_csv, prd_a_markdown
from speclab.texto import parrafo

SALUDO = "Soy SpecLab, tu asistente para definir productos de software. Cuéntame qué aplicación quieres crear."
AVISO_PRD_GENERADO = parrafo("""
    He generado el PRD. Ahora cuéntame tus preferencias o restricciones técnicas (tecnologías, despliegue,
    equipo…). Cuando quieras, pulsa «Generar documento técnico».
""")
AVISO_DOCUMENTO_GENERADO = parrafo("""
    He generado el documento técnico. Puedes revisarlo, descargarlo o seguir corrigiendo y pulsar
    «Actualizar documento técnico».
""")
AVISO_VUELTA_PRODUCTO = "Volvemos a la definición del producto. ¿Qué quieres corregir? Después pulsa «Actualizar PRD»."
LONGITUD_EXTRACTO = 250


@dataclass(frozen=True)
class Mensaje:
    rol: Rol
    contenido: str
    fase: Fase


@dataclass(frozen=True)
class FuenteRecuperada:
    fuente: str
    extracto: str


@dataclass
class Sesion:
    """Conversación, fase y últimas versiones válidas de los documentos."""

    mensajes: list[Mensaje] = field(default_factory=lambda: [Mensaje(Rol.ASISTENTE, SALUDO, Fase.PRODUCTO)])
    fase: Fase = Fase.PRODUCTO
    preferencias_tecnicas: list[str] = field(default_factory=list)
    prd: PRD | None = None
    prd_markdown: str | None = None
    historias_csv: str | None = None
    documento_tecnico: DocumentoTecnico | None = None
    documento_tecnico_markdown: str | None = None
    fuentes_recuperadas: list[FuenteRecuperada] = field(default_factory=list)
    prd_pendiente: bool = False
    documento_tecnico_pendiente: bool = False

    # --- Consultas ----------------------------------------------------------------
    def turnos(self, fase: Fase | None = None) -> list[tuple[Rol, str]]:
        """(rol, contenido) de los mensajes, opcionalmente solo de una fase."""
        return [(m.rol, m.contenido) for m in self.mensajes if fase is None or m.fase == fase]

    @property
    def hay_descripcion_producto(self) -> bool:
        return any(m.rol == Rol.USUARIO and m.fase == Fase.PRODUCTO for m in self.mensajes)

    @property
    def preferencias(self) -> str:
        return "\n".join(f"- {texto}" for texto in self.preferencias_tecnicas)

    # --- Transiciones -------------------------------------------------------------
    def añadir(self, rol: Rol, contenido: str) -> None:
        self.mensajes.append(Mensaje(rol, contenido, self.fase))

    def registrar_turno(self, pregunta: str, respuesta: str) -> None:
        """Guarda un intercambio y marca como desactualizado el documento al que afecta."""
        self.añadir(Rol.USUARIO, pregunta)
        self.añadir(Rol.ASISTENTE, respuesta)
        if self.fase == Fase.TECNICA:
            self.preferencias_tecnicas.append(pregunta)
            if self.documento_tecnico is not None:
                self.documento_tecnico_pendiente = True
        elif self.prd is not None:
            self.prd_pendiente = True

    def volver_a_producto(self) -> None:
        self.fase = Fase.PRODUCTO
        self.añadir(Rol.ASISTENTE, AVISO_VUELTA_PRODUCTO)

    def aplicar_prd(self, prd: PRD) -> None:
        """Sustituye el PRD por uno válido; el documento técnico, si existe, queda pendiente."""
        markdown, csv = prd_a_markdown(prd), historias_a_csv(prd)  # Antes de tocar el estado.
        self.prd, self.prd_markdown, self.historias_csv = prd, markdown, csv
        self.prd_pendiente = False
        if self.documento_tecnico is not None:
            self.documento_tecnico_pendiente = True
        self.fase = Fase.TECNICA
        self.añadir(Rol.ASISTENTE, AVISO_PRD_GENERADO)

    def aplicar_documento_tecnico(self, documento: DocumentoTecnico, recuperados: list[Document]) -> None:
        markdown = documento_tecnico_a_markdown(documento)  # Antes de tocar el estado.
        fuentes = [
            FuenteRecuperada(d.metadata.get(METADATO_FUENTE, FUENTE_DESCONOCIDA), d.page_content[:LONGITUD_EXTRACTO])
            for d in recuperados
        ]
        self.documento_tecnico, self.documento_tecnico_markdown = documento, markdown
        self.fuentes_recuperadas = fuentes
        self.documento_tecnico_pendiente = False
        self.añadir(Rol.ASISTENTE, AVISO_DOCUMENTO_GENERADO)
