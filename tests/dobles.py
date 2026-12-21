"""Datos de ejemplo y dobles de prueba compartidos."""

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.retrievers import BaseRetriever
from langchain_core.runnables import RunnableLambda

from speclab.dominio.esquemas import PRD, DocumentoTecnico


def prd_valido(**cambios) -> PRD:
    datos = {
        "introduccion": "Aplicación de tareas para equipos pequeños.",
        "objetivos": ["Organizar tareas", "Compartir el progreso"],
        "casos_uso": [
            {
                "identificador": "CU-01",
                "nombre": "Crear tarea",
                "actor": "Usuario",
                "descripcion": "El usuario crea una tarea | con barra\ny salto",
            },
            {
                "identificador": "CU-02",
                "nombre": "Ver panel",
                "actor": "Usuario",
                "descripcion": "El usuario ve el panel del equipo.",
            },
        ],
        "historias_usuario": [
            {
                "identificador": "HU-01",
                "titulo": "Alta de tareas",
                "caso_uso_asociado": "CU-01",
                "enunciado": "Como usuario, quiero crear tareas, para organizarme.",
                "criterios_aceptacion": ["La tarea se guarda", "Aparece en la lista"],
            },
            {
                "identificador": "HU-02",
                "titulo": "Panel",
                "caso_uso_asociado": "CU-02",
                "enunciado": "Como usuario, quiero ver el panel, para conocer el progreso.",
                "criterios_aceptacion": ["Muestra las tareas del equipo"],
            },
        ],
    }
    datos.update(cambios)
    return PRD.model_validate(datos)


def documento_valido(**cambios) -> DocumentoTecnico:
    datos = {
        "contexto_restricciones": "Equipo pequeño; despliegue en la nube.",
        "tecnologias": [{"nombre": "FastAPI", "funcion": "API", "justificacion": "Ligera", "estado": "recomendada"}],
        "organizacion_integracion": "Backend y frontend separados.",
        "reglas_desarrollo": ["Tests en cada PR"],
        "fuentes": [
            {"fuente": "backend/fastapi.md", "uso": "Elección del backend"},
            {"fuente": "inventada.md", "uso": "No recuperada"},
        ],
        "decisiones_pendientes": ["Base de datos"],
    }
    datos.update(cambios)
    return DocumentoTecnico.model_validate(datos)


def doc(fuente: str | None, texto: str = "texto") -> Document:
    metadata = {} if fuente is None else {"source": fuente}
    return Document(page_content=texto, metadata=metadata)


class ModeloEstructuradoFalso:
    """Doble de un modelo de chat con salida estructurada.

    Los modelos falsos de langchain_core no implementan with_structured_output
    (lanzan NotImplementedError), así que se usa este doble. Devuelve en orden las
    salidas indicadas; si una salida es una excepción, la lanza.
    """

    def __init__(self, salidas):
        self.salidas = list(salidas)
        self.esquemas = []
        self.mensajes = []  # Mensajes recibidos en cada llamada.

    def with_structured_output(self, esquema):
        self.esquemas.append(esquema)
        return RunnableLambda(self._responder)

    def _responder(self, valor_prompt):
        self.mensajes.append(valor_prompt.to_messages())
        salida = self.salidas.pop(0)
        if isinstance(salida, BaseException):
            raise salida
        return salida

    @property
    def llamadas(self) -> int:
        return len(self.mensajes)


class ModeloRegistrador:
    """Runnable que hace de modelo de chat y guarda los mensajes que recibe."""

    def __init__(self, respuesta: str = "respuesta"):
        self.mensajes = []
        self.respuesta = respuesta
        self.runnable = RunnableLambda(self._responder)

    def _responder(self, valor_prompt):
        self.mensajes.append(valor_prompt.to_messages())
        return AIMessage(content=self.respuesta)


class RecuperadorFalso(BaseRetriever):
    """Devuelve documentos fijos por consulta y registra las consultas recibidas."""

    respuestas: dict[str, list[Document]] = {}
    consultas: list[str] = []

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        self.consultas.append(query)
        return list(self.respuestas.get(query, []))
