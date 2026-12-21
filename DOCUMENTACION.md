# Documentación del laboratorio — 101-speclab (Lab 3)

Registro paso a paso de la configuración, decisiones técnicas y desarrollo del laboratorio **101-speclab** (base de trabajo para la entrega final **speclab**).

---

## 1. Configuración del repositorio Git

- **Origen de la plantilla:** `https://github.com/RicardoMoya/101_SpecLab_template`
- **Repositorio propio:** `https://github.com/jaimebarez/101_SpecLab` (creado privado; ahora es público para la entrega)

### Acciones realizadas

1. Creación del repositorio privado en GitHub mediante `gh CLI`:
   ```bash
   gh repo create 101_SpecLab --private
   ```
2. Reconfiguración de remotos locales manteniendo el historial de commits original y conservando la plantilla como `upstream`:
   ```bash
   git remote rename origin upstream
   git remote add origin https://github.com/jaimebarez/101_SpecLab.git
   git push -u origin main
   ```

---

## 2. Entorno Python con `uv`

- **Gestor:** `uv 0.14.0`
- **Versión de Python:** `3.12.16` (fijada en `.python-version` y `requires-python = ">=3.12,<3.13"` en `pyproject.toml`)
- **Arquitectura del equipo:** macOS Intel (`x86_64`)

### Motivo de la elección de Python 3.12

Para las versiones compatibles declaradas en `pyproject.toml` (`chromadb~=1.5.9`, `langchain-chroma~=1.1.0`, `langchain-core~=1.6.12`, `langchain-google-genai~=4.4.2`, `unstructured[md]~=0.27.36`, `pydantic~=2.14.2`, `streamlit~=1.49`), Python 3.12 ofrece el mejor equilibrio entre compatibilidad y disponibilidad de *wheels* precompilados para dependencias nativas en macOS `x86_64`.

### Archivos de configuración creados

- `.python-version`: fija Python `3.12`.
- `.gitignore`: excluye `.venv/`, `.env`, `.env.*`, `__pycache__/`, cachés y `.DS_Store` para evitar subir el entorno virtual o credenciales al repositorio. `chroma_db/` sí se versiona, porque el despliegue la necesita ya indexada.
- `pyproject.toml`: define el proyecto `101-speclab` y sus dependencias directas con versiones compatibles (`~=`).
- `uv.lock`: fichero de bloqueo reproducible con todos los paquetes resueltos (unos 180; `uv lock` cuenta alguno más por las variantes de macOS Intel); aquí están las versiones exactas.

### Por qué se conserva `requirements.txt` junto a `pyproject.toml`

Con `uv`, `pyproject.toml` y `uv.lock` bastan para reproducir el entorno. Se mantiene `requirements.txt` por compatibilidad con `pip install -r requirements.txt`, que usaba la plantilla, y para entornos sin `uv`. Se regenera con `uv export --no-hashes --no-emit-project --no-dev -o requirements.txt` (exportación completa de `uv.lock`; no se edita a mano).

### Incidencia resuelta en macOS `x86_64`

Al resolver las dependencias en macOS Intel (`x86_64`), las versiones más recientes de algunos paquetes transitivos (`onnxruntime==1.32.0`, `llvmlite==0.50.0`, `numba==0.68.1`, `cryptography==51.0.1`, `bcrypt==5.1.0`) no publican *wheels* para `macosx_x86_64` y `llvmlite` fallaba al intentar compilarse desde fuente sin LLVM instalado.

Se resolvió añadiendo la siguiente configuración en `pyproject.toml`:

```toml
[tool.uv]
required-environments = [
    "sys_platform == 'darwin' and platform_machine == 'x86_64'",
]
no-build-package = [
    "llvmlite",
    "numba",
    "cryptography",
    "bcrypt",
]
```

Con ello, `uv` selecciona automáticamente las versiones compatibles con *wheels* precompilados para `macosx_x86_64` (`onnxruntime==1.23.2`, `llvmlite==0.45.1`, `numba==0.62.1`, `cryptography==48.0.1`, `bcrypt==5.0.0`), sin cambiar las versiones de las dependencias directas resueltas en `uv.lock`.

> - `required-environments` **no restringe** el proyecto a macOS Intel: el `uv.lock` sigue siendo multiplataforma (Linux, Windows, macOS Apple Silicon e Intel).
> - Se prefirieron *wheels* a compilar porque `onnxruntime==1.32.0` no ofrece código fuente en PyPI y compilar `llvmlite`, `cryptography` o `bcrypt` exigiría toolchains de LLVM y Rust.
> - **Impacto funcional:** nulo. Las dependencias directas no cambian, los embeddings se generan con la API de Google (no con ONNX local) y solo se procesa Markdown. A largo plazo habría que vigilar parches de `cryptography` y `bcrypt`.

### Comandos para reproducir y usar el entorno

Están en el [README › Puesta en marcha](README.md#puesta-en-marcha), para no mantenerlos en dos sitios.

---

## 3. Implementación del asistente

- **Modelos:** chat `gemini-flash-latest` (configurable en la barra lateral) y embeddings `gemini-embedding-001` (3.072 dimensiones). La clave se lee de `GOOGLE_API_KEY` (entorno o `.env`, ignorado por git) o se escribe en la barra lateral; nunca se guarda.

### Decisiones de diseño

El código está en el paquete `speclab/` (subpaquetes `dominio/`, `generacion/` y `conocimiento/`); `app.py` queda en la raíz para que, al ejecutarlo, Python encuentre el paquete sin instalarlo. Las excepciones propias están en `speclab/excepciones.py` y las fases, roles y la clave de metadatos `source`, en `speclab/dominio/tipos.py`, para que ninguna capa dependa de otra solo por un tipo.

| Módulo | Decisión |
|---|---|
| `speclab/conocimiento/almacen.py` | Fábricas compartidas: `crear_embeddings(api_key, Tarea)` y `abrir_base(embeddings)`. Es el único sitio que sabe qué proveedor y qué colección se usan, así que indexación y consulta no pueden desincronizarse. `Tarea` distingue `RETRIEVAL_DOCUMENT` (indexación) y `RETRIEVAL_QUERY` (consulta). |
| `speclab/conocimiento/indexador.py` | Un documento por Markdown (`partition_md` de Unstructured), sin fragmentar: ninguno supera los 5,5 k caracteres, así que caben en el límite de embeddings. Metadatos: `source` (ruta relativa), `area`, `titulo`. Se indexa en una colección temporal (`speclab_nueva`) que solo sustituye a `speclab` al terminar: si el proveedor falla a mitad, la base anterior sigue intacta. `unstructured` se importa solo al indexar para que la app arranque ligera. |
| `speclab/conocimiento/rag.py` | `crear_recuperador(api_key)` abre la base una vez; `recuperar_contexto_tecnico(prd, preferencias, recuperador)` recibe ese recuperador ya creado en lugar de crearlo dentro (inyección de dependencias; `cadenas.py` hace lo mismo con el modelo de lenguaje, `llm`), lanza dos consultas (preferencias y resumen del PRD) y elimina duplicados por fuente. Se ejecuta **solo** al generar o actualizar el documento técnico. Sin base documental lanza `BaseDocumentalNoDisponible`. |
| `speclab/generacion/cadenas.py` | `with_structured_output` + Pydantic, con un reintento y validación adicional (la introducción tiene texto y cada historia cita un caso de uso existente). Las listas que no pueden venir vacías se declaran en el esquema con `Field(min_length=1)`. `generar_documento_tecnico` da formato a los documentos recuperados y, tras validar, descarta las fuentes que no estén entre ellos. Una salida vacía, que no cumple el esquema o incoherente se convierte en `SalidaInvalida`; los errores del proveedor se propagan para que `errores.py` los traduzca. También convierte la conversación en mensajes de LangChain (`a_historial`). |
| `speclab/sesion.py` | Clase `Sesion` (dataclass) con el estado y sus transiciones: `registrar_turno`, `aplicar_prd`, `aplicar_documento_tecnico`, `volver_a_producto`. Las fases (`Fase`) y los roles son `Enum`. No depende de Streamlit, así que se prueba sin interfaz. |
| `speclab/errores.py` | Traduce las excepciones por tipo (`ModelAuthenticationError`, `ModelRateLimitError`…) y por el código HTTP de Google que viaja en la cadena de causas, no comparando textos. |
| `app.py` | Solo interfaz: guarda una `Sesion` en `st.session_state`, llama a los módulos y muestra. Los documentos y el CSV se guardan en la sesión y las descargas usan lo guardado, sin llamar al modelo; un fallo conserva la última versión válida. Muestra la versión (`config.VERSION`, de `pyproject.toml`) en la barra lateral para saber qué versión está desplegada. |
| `speclab/exportadores.py` | Markdown y CSV deterministas, sin LLM. El PRD y el documento técnico se escriben con plantillas Jinja2 (`speclab/plantillas/`), que se leen como el documento final. Los errores salen pronto: las plantillas se cargan al arrancar y un campo que no existe lanza un error (`StrictUndefined`) en vez de salir vacío. |

### Retirada de `langchain-community`

- **Motivo:** LangChain retiró el paquete el 2026-05-22 y archivó su repositorio el 2026-06-19 ([issue #674](https://github.com/langchain-ai/langchain-community/issues/674)). Ya no recibe correcciones, tampoco de seguridad, y al importarlo avisa con un `DeprecationWarning`. SpecLab solo usaba `UnstructuredMarkdownLoader(..., mode="single")`, que llamaba a `partition_md` de `unstructured` y unía los elementos con `"\n\n"`.
- **Sustitución:** `leer_markdown()` en `speclab/conocimiento/indexador.py` hace lo mismo con `unstructured` directamente, así que el enunciado se sigue cumpliendo (Unstructured interpreta el Markdown). Se descartó `langchain-unstructured`, el reemplazo que indica LangChain: no tiene modo `"single"` y añade otro paquete y dependencias del sistema ([guía](https://docs.langchain.com/oss/python/integrations/document_loaders/unstructured_file)).
- **Comprobado:** con la misma versión de `unstructured`, el texto y los metadatos de los 46 documentos son idénticos a los del cargador anterior, por lo que `chroma_db/` sigue siendo válida. `uv remove langchain-community` quita 5 paquetes del lock y no cambia ninguna versión.

### Modelo de spaCy `en_core_web_sm` como dependencia

- **Problema:** `unstructured` necesita `en_core_web_sm` 3.8.0 para las heurísticas con las que clasifica el texto (`unstructured/nlp/tokenize.py`). Si no está instalado, lo descarga de GitHub la primera vez que se usa y lo instala en el entorno. Cada `uv sync` y cada despliegue lo borraba, porque no estaba en el lock. Así que la primera indexación después de un despliegue lo descargaba (unos 12 MB) y fallaba si GitHub no respondía.
- **Solución:** se declara como dependencia con la URL de su *wheel*, en `[tool.uv.sources]`, la misma versión que fija `unstructured`. `uv.lock` guarda su hash, que coincide con el que comprueba `unstructured`. Se instala al desplegar y ya no se descarga mientras se usa la app. Es la solución que aplica, por ejemplo, [intel/enterprise-rag #146](https://github.com/intel/enterprise-rag/pull/146).

### Estilo del código: ruff y black

- **Herramientas:** `ruff` (0.17.6) y `black` (26.12.0), en el grupo `dev` con versión exacta, para que el editor, la terminal y otras personas formateen igual. Se eligieron versiones publicadas hace más de dos semanas.
- **Configuración** (`pyproject.toml`): líneas de 120 caracteres y Python 3.12. `black` se encarga del formato (indentación, saltos de línea, comillas). `ruff` comprueba errores de estilo y de código (`E`, `W`, `F`) y el orden de los imports (`I`), con `speclab`, `scripts` y los auxiliares de `tests/` como módulos propios. `_papelera/` queda excluida.
- **Uso:** `uv run --group dev ruff check --fix .` y después `uv run --group dev black .`. Si la extensión de ruff del editor lee `pyproject.toml`, aplica las mismas reglas.
- **Sin rutas añadidas a mano en `sys.path`:** los scripts se lanzan como módulos (`python -m scripts.<nombre>`) y pytest añade la raíz con `pythonpath = ["."]`.

### Revisión final del proyecto (v0.11.0)

Una revisión completa del repositorio, hecha por un agente sin contexto previo, encontró dos problemas en lo que genera la app. Se veían en el ejemplo:

- **Estado de las tecnologías:** el documento técnico marcaba como «confirmada» tecnologías que el usuario no había pedido (Next.js, Express) y como «pendiente» las que sí pidió (PostgreSQL, MinIO). `estado` era texto libre. Ahora es `Literal["confirmada", "recomendada", "pendiente"]` con su definición en el esquema, y `DOCUMENTO_TECNICO_PROMPT` explica cada valor. El prompt también prohíbe sustituir una tecnología pedida o incluir tecnologías ajenas al producto.
- **Generación por chat:** el asistente ofrecía «o pídemelo» para generar los documentos, pero solo se generan con los botones. Los dos prompts de conversación lo indican ahora.

La revisión también corrigió documentación desfasada, quitó repeticiones de código y unificó la lectura de `.env` en `speclab/entorno.py` (antes había dos lectores con reglas distintas). Se quitaron de la documentación las cifras que envejecen y los comandos repetidos: viven en el README o en el docstring del fichero correspondiente.

### Resumen de lo confirmado y lo pendiente (v0.11.1)

El enunciado pide señalar lo que sigue sin definirse. Como el PRD de la plantilla no tiene un apartado para eso, lo hace el asistente en el chat: cuando ya no necesita preguntar más, da un único resumen con «Confirmado» y «Pendiente». Un test comprueba que los prompts lo piden.

### Mapeo del CSV a Jira (CSV Importer)

Cada columna del CSV se importa en el campo de Jira del mismo nombre; la tabla con el contenido de cada una está en el [README › Exportación a Jira](README.md#exportación-a-jira). Ejemplo generado: [`Ejemplo_conversacion/historias_usuario.csv`](Ejemplo_conversacion/historias_usuario.csv).

### Ejemplo regenerable (generado con Gemini real)

[`Ejemplo_conversacion/`](Ejemplo_conversacion/) contiene un ejemplo completo generado con la propia aplicación: la conversación (`Ejemplo_conversacion_SpecLab.md`) y sus descargas (`PRD.md`, `docu_tech.md` e `historias_usuario.csv`). Sustituye al ejemplo de la plantilla del curso.

- **Cómo se regenera:** `uv run python -m scripts.generar_ejemplo`. Reproduce el flujo de la app con las mismas funciones (`Sesion`, cadenas, RAG y exportadores) y escribe los cuatro ficheros solo si todo ha ido bien. Usa la clave de `.env` y una copia temporal de `chroma_db/`.
- **Mensajes del usuario:** `mensajes_usuario.md` tiene el primer mensaje de cada fase y una ficha de lo que sabe el usuario. Las demás respuestas las genera un segundo Gemini (temperatura 0) que contesta a lo que SpecLab acaba de preguntar, así que la conversación es coherente aunque las preguntas cambien entre ejecuciones; la ficha fija el contenido, no el texto exacto. El ejemplo es propio: compraventa de pisos con Flask, PostgreSQL, Jinja2 y Docker, con 6 turnos de producto y 5 técnicos.
- **Corrección que reveló el ejemplo (v0.10.4):** el PRD salía sin tildes ni eñes. `PRD_PROMPT` pide ahora ortografía correcta, como el del documento técnico, y un test unitario y el de integración lo comprueban.

### Pruebas realizadas

- **Automáticas** (`uv run --group dev pytest`): sesión y marcas de pendiente, cadenas con modelos falsos (reintento y `SalidaInvalida`), RAG con recuperador falso y base temporal, indexador (un fallo a mitad conserva la base anterior), traducción de errores, exportadores y la app con `streamlit.testing`. No llaman a la API de Google ni tocan `chroma_db/`. `pytest` está en el grupo `dev`, que no se instala por defecto (`default-groups = []`), así que Streamlit Cloud no lo instala.
- **Integración con Gemini real** (`-m integracion`, fuera de las pruebas por defecto; se saltan sin clave o ante un 429 o 5xx): recorrido completo (idea → PRD válido → preferencia técnica → documento técnico con fuentes del corpus → corrección → «Actualizar PRD» → descargas), relevancia del RAG (una preferencia por FastAPI recupera `02_backend/fastapi.md`) y clave inválida traducida al mensaje correcto. Comprueban estructura y propiedades, no texto exacto; el detalle está en el docstring del fichero.
- **RAG selectivo:** la conversación no consulta el índice del corpus; solo lo hace «Generar/Actualizar documento técnico», una vez por acción y con dos búsquedas. «No consultar el índice» no impide que el modelo use conocimiento general.
- **Errores:** sin `chroma_db/` → mensaje claro y PRD conservado; clave inválida → «La clave de Google no es válida…» sin perder el trabajo; salida estructurada inválida → `SalidaInvalida` y última versión conservada.

### Despliegue y pruebas en Streamlit Cloud y Jira (v0.11.1)

- **App desplegada:** <https://101speclab-gmpgtxaceqgkb8kaopyhbn.streamlit.app/>, con Python 3.12 y sin secretos (cada visitante escribe su clave). El repositorio se hizo público porque Cloud no podía leer el privado.
- **Recorrido en la app desplegada:** idea de compraventa de pisos → el asistente hace preguntas de aclaración → PRD → preferencias («Flask y PostgreSQL con Docker») → documento técnico con 6 documentos recuperados del corpus (entre ellos `flask.md` y `docker_y_contenedores.md`) → corrección («los compradores deben poder valorar los anuncios») → «Actualizar PRD», que añade una historia de valoraciones y deja el documento técnico marcado como desactualizado → descargas.
- **Importación en Jira:** el CSV de la app se importó con Jira CSV Importer en un sitio de Jira Cloud de prueba (cada importación crea un espacio nuevo, de software y Kanban). Se probó con el CSV de 6 historias del ejemplo anterior y con el de 5 historias descargado de la app desplegada: el mapeo automático acertó (`Summary` → Resumen, `Issue Type` → Tipo de Incidencia, `Description` → Descripción, `Labels` → Etiquetas; `Story` → `Story`), la lista mostró todas las historias y la de valoraciones tenía enunciado, caso de uso, criterios de aceptación y etiqueta `speclab`. Tras migrar, Jira muestra un aviso de refresco y la lista puede salir vacía unos minutos; se arregla recargando.

### Cómo desplegar en Streamlit Community Cloud

1. Subir el repositorio a GitHub, rama `main`. Incluye `app.py`, `chroma_db/` (ya indexada), `pyproject.toml` y `uv.lock`.
2. Crear la app apuntando a `app.py` y elegir **Python 3.12** en *Advanced settings* → *Python version* (el `uv.lock` exige `==3.12.*`; Cloud no lee `.python-version` ni `requires-python`).
3. No hace falta configurar secretos: cada visitante escribe su clave de Google en la barra lateral.

**Qué fichero de dependencias usa Cloud.** Usa **un único** fichero, el primero que encuentra, con esta prioridad: `uv.lock` › `Pipfile` › `environment.yml` › `requirements.txt` › `pyproject.toml` ([documentación](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)). Como el repositorio tiene `uv.lock`, **la app desplegada se instala desde `uv.lock` y se ignora `requirements.txt`**. El lock está sincronizado con `pyproject.toml` (`uv lock --check`) e incluye *wheels* para Linux. Si cambian las dependencias hay que actualizar ambos ficheros (`uv lock` y, si se desea, regenerar `requirements.txt`).

### Comprobación previa y guía de despliegue: `scripts/preflight_despliegue.py`

Streamlit Community Cloud **solo permite crear la app desde su web** (la [documentación oficial](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) no describe ninguna CLI, API ni GitHub Action de despliegue). Lo que sí se puede automatizar es todo lo previo, y de eso se encarga el script, que no modifica el directorio de trabajo (solo hace `git fetch` para comparar con GitHub) ni necesita la API key:

```bash
uv run python -m scripts.preflight_despliegue
```

Comprueba que no haya cambios sin commitear y que `HEAD` coincida con `origin/<rama>` (Cloud despliega solo lo publicado), que `uv.lock` exista, esté sincronizado con `pyproject.toml` (`uv lock --check`) e incluya paquetes para Linux, que `chroma_db/` esté versionada con tantos documentos como `.md` hay en `corpus/`, que `.env` no esté versionado ni haya ninguna clave de Google (`AIza…`) en los ficheros versionados, y que exista `app.py`.

Si no hay errores, el script termina con código 0 e **imprime las instrucciones de despliegue con los valores exactos del formulario** (repositorio, rama, fichero principal y Python 3.12) y los enlaces a https://share.streamlit.io y a los ajustes del repositorio, que las terminales modernas permiten abrir con un clic (`Cmd`+clic en macOS). Si hay errores, termina con código 1 y no imprime las instrucciones. Los avisos (⚠) no bloquean.

Flujo completo: `git push origin main` → `uv run python -m scripts.preflight_despliegue` → seguir los pasos que imprime → probar la app desplegada.

> **Ojo con `chroma_db/`:** ejecutar la app en local abre ChromaDB y SQLite modifica `chroma_db/chroma.sqlite3` aunque los datos no cambien, así que `git status` lo mostrará como modificado. No lo commitees: descártalo con `git restore chroma_db` (solo se vuelve a commitear si reindexas en local, con el indexador o con el botón «Indexar corpus»). El script de comprobación cuenta los documentos sobre una copia temporal para no provocar este efecto.
