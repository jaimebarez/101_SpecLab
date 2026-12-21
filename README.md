# SpecLab — Asistente para definir productos de software

SpecLab es un asistente conversacional que transforma una idea inicial en documentación para desarrollar un producto de software. En una única conversación aclara qué se quiere construir, genera un **PRD** y propone, apoyándose en un corpus técnico mediante RAG, cómo abordarlo técnicamente. No genera el código del producto.

Es la solución del Laboratorio 3 de Procesamiento del Lenguaje Natural (Máster en IA, U-tad), construida sobre la [plantilla del curso](https://github.com/RicardoMoya/101_SpecLab_template) con LangChain, Gemini, ChromaDB, Pydantic y Streamlit. Las decisiones, el entorno y las pruebas están en [DOCUMENTACION.md](DOCUMENTACION.md).

**Aplicación desplegada:** <https://101speclab-gmpgtxaceqgkb8kaopyhbn.streamlit.app/> (cada visitante usa su propia API key de Google, escrita en la barra lateral).

## Puesta en marcha

**Requisitos:** Python 3.12, [uv](https://docs.astral.sh/uv/) y una API key de Google AI Studio (`GOOGLE_API_KEY`), que nunca se guarda en el repositorio.

```bash
uv sync --python 3.12                               # entorno y dependencias (o: pip install -r requirements.txt)
export GOOGLE_API_KEY="tu_clave"                    # alternativas: fichero .env (ignorado por git), secretos de Streamlit o la barra lateral
uv run python -m speclab.conocimiento.indexador     # 1) indexa el corpus en chroma_db/
uv run streamlit run app.py                         # 2) lanza la aplicación
```

El repositorio ya incluye `chroma_db/` indexada, así que el paso 1 solo hace falta si cambia el corpus (también se puede reindexar desde la barra lateral, botón *Indexar corpus*). Las pruebas están en «Verificación».

## Flujo de uso

La ejecución la controla Python: un único asistente, un único hilo y cadenas de LangChain (sin agentes ni LangGraph). La fase actual se muestra en pantalla.

1. **Definición del producto:** el usuario describe su idea y SpecLab hace preguntas para aclararla.
2. **Generar PRD:** salida estructurada con Pydantic, convertida a Markdown (introducción, objetivos, casos de uso e historias de usuario con criterios de aceptación). La app pasa a la fase técnica.
3. **Preferencias técnicas:** en el mismo hilo, el asistente recoge restricciones y decisiones tecnológicas.
4. **Generar documento técnico:** se recupera documentación del corpus y se genera la propuesta (contexto, tecnologías con su estado, componentes, reglas de desarrollo, fuentes y decisiones pendientes).
5. **Descargas:** `PRD.md`, `docu_tech.md` y el CSV para Jira, a partir de los resultados guardados, sin llamar al modelo.

Con *Corregir el producto* se vuelve a la fase de producto sin perder los documentos. Si una corrección afecta a un documento ya generado, la app lo marca como **desactualizado** y ofrece actualizarlo; al actualizar el PRD, el documento técnico queda pendiente porque depende de él. El estado se conserva entre interacciones en `st.session_state`.

## Arquitectura

El código está en el paquete `speclab/`, por capas; `app.py` queda en la raíz. Las dependencias van en un solo sentido: `generacion`, `conocimiento` y `sesion` (con `exportadores`) dependen de `dominio`, y solo `app.py` los usa a todos.

| Archivo o carpeta | Responsabilidad |
|---|---|
| `app.py` | Interfaz Streamlit: lee los controles, llama a los demás módulos y muestra el resultado. |
| `speclab/config.py` | Rutas y parámetros: modelos, embeddings `gemini-embedding-001`, temperatura, `SEARCH_K = 3`; lee `.env` si existe. |
| `speclab/sesion.py` | Estado de la sesión y sus transiciones (fases, documentos pendientes, últimas versiones válidas), sin depender de Streamlit. |
| `speclab/dominio/` | Modelos Pydantic `PRD` y `DocumentoTecnico`, y tipos compartidos. |
| `speclab/generacion/` | `prompts.py` (instrucciones por fase y de generación) y `cadenas.py` (conversación y generación estructurada con reintento y validación adicional). |
| `speclab/conocimiento/` | `almacen.py` (embeddings y ChromaDB), `indexador.py` (carga e indexación del corpus) y `rag.py` (qué consultar y recuperación). |
| `speclab/iconos.py` | Iconos de la interfaz, en un solo `Enum`. |
| `speclab/exportadores.py`, `errores.py`, `excepciones.py` | Markdown y CSV sin llamar al modelo; mensajes de error para la interfaz; excepciones propias (`SalidaInvalida`, `BaseDocumentalNoDisponible`). |
| `speclab/plantillas/` | Plantillas Jinja2 de `PRD.md` y `docu_tech.md`, que rellena `exportadores.py`. |
| `tests/`, `scripts/` | Pruebas con pytest; herramientas (`preflight_despliegue.py`, `generar_ejemplo.py`), que se lanzan como `uv run python -m scripts.<nombre>`. |
| `corpus/`, `chroma_db/` | Fichas técnicas en Markdown y su base vectorial ya indexada (se versiona porque el despliegue la necesita). |

## Corpus, indexación y RAG selectivo

El corpus tiene **46 documentos Markdown** en diez áreas (fundamentos web, backend, frontend, datos, búsqueda, APIs, arquitectura, seguridad, calidad y operación, y selección de tecnologías). Son fichas genéricas que no obligan a usar todas las tecnologías que recogen.

**Cada Markdown se indexa como un documento completo, sin fragmentación ni solapamiento** (`partition_md` de Unstructured; ninguno supera los 5,5 k caracteres). Se guardan en ChromaDB el texto, su embedding y la procedencia en metadatos (`source`, `area`, `titulo`).

- La **conversación nunca consulta el índice del corpus**; el modelo sí puede usar su conocimiento general.
- La recuperación se activa **solo al generar o actualizar el documento técnico**, una vez por acción: dos búsquedas (preferencias técnicas y resumen del PRD), con `k = 3` cada una, sin duplicados por fuente.
- **Qué es `k`:** el número de documentos que devuelve cada búsqueda, los `k` cuyo *embedding* está más cerca del de la consulta. Con dos búsquedas llegan al prompt entre 3 y 6 documentos. Como cada documento es un Markdown completo, un `k` mayor llenaría el prompt de contexto poco relevante y uno menor dejaría fuera áreas del corpus. Se cambia en `SEARCH_K` (`speclab/config.py`).
- Los documentos recuperados van al prompt numerados y con su procedencia; las fuentes que cite el modelo y no estén entre ellos se descartan. La documentación fundamenta la propuesta, pero no garantiza su corrección: lo que falte queda en *decisiones pendientes*.

## Errores y validación

- Si una generación falla se **conserva la última versión válida** y la interfaz explica qué ha pasado: falta de base documental, clave ausente o inválida, o salida estructurada inválida (`SalidaInvalida`).
- Pydantic comprueba los tipos y que no vengan vacías las listas imprescindibles (objetivos, casos de uso, historias, criterios de aceptación, tecnologías y reglas de desarrollo), no la coherencia del contenido. Por eso hay validación adicional: la introducción debe tener texto y cada historia, citar un caso de uso existente.
- El mensaje de `SalidaInvalida` indica el campo que falla y el motivo, por ejemplo `historias_usuario.0.criterios_aceptacion: está vacía`.

## Exportación a Jira

El CSV se importa con Jira CSV Importer (sin conexión a la API de Jira).

| Columna CSV | Campo de Jira | Contenido |
|---|---|---|
| `Summary` | Summary | «HU-xx. título» |
| `Issue Type` | Issue Type | `Story` |
| `Description` | Description | Enunciado «Como…, quiero…, para…» + caso de uso + criterios de aceptación |
| `Labels` | Labels | `speclab` |

## Despliegue en Streamlit Community Cloud

```bash
uv run python -m scripts.preflight_despliegue
```

Comprueba el estado de git, `uv.lock`, que `chroma_db/` esté versionada y completa, y que no haya secretos; si todo está bien, imprime los valores del formulario de despliegue. La versión (`pyproject.toml`) se ve en la barra lateral; al publicar algo nuevo, súbela y ejecuta `uv lock`. Detalle en [DOCUMENTACION.md](DOCUMENTACION.md).

## Ejemplos y verificación

- [`Ejemplo_conversacion/`](Ejemplo_conversacion/): ejemplo completo generado con esta aplicación y Gemini real (conversación, `PRD.md`, `docu_tech.md` e `historias_usuario.csv`). Se regenera con `uv run python -m scripts.generar_ejemplo` (gasta llamadas a la API).
- **Pruebas unitarias:** `uv run --group dev pytest`. Con dobles del modelo y de los embeddings; no llaman a Google.
- **Pruebas de integración:** `uv run --group dev pytest -m integracion`. Con la API real (usan `GOOGLE_API_KEY` o `.env` y se saltan si no hay clave): recorrido completo idea → PRD → documento técnico → corrección → descargas, relevancia del RAG y clave inválida.

El recorrido también se ha probado a mano en el navegador. Resultados en [DOCUMENTACION.md › Pruebas realizadas](DOCUMENTACION.md).
