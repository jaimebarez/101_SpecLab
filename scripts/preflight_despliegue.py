#!/usr/bin/env python3
"""Comprobación previa al despliegue en Streamlit Community Cloud.

Streamlit Community Cloud solo permite crear la app desde su web, así que este script
automatiza todo lo que se puede comprobar antes y, al final, imprime las instrucciones
y los valores exactos del formulario, con enlaces pinchables en la consola.

Uso (desde la raíz del proyecto):
    uv run python -m scripts.preflight_despliegue

Código de salida: 0 si no hay errores bloqueantes (✘), 1 si los hay. Los avisos (⚠) no
bloquean. No modifica el directorio de trabajo (solo hace `git fetch` para comparar con
GitHub), no necesita la API key y no contacta con Streamlit.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from speclab.config import CHROMA_DB_PATH, COLLECTION_NAME, COMANDO_INDEXAR, DIRECTORIO

RAIZ = DIRECTORIO

STREAMLIT_URL = "https://share.streamlit.io"
RAMA_ESPERADA = "main"
FICHERO_APP = "app.py"
PYTHON_ESPERADO = "3.12"
# Las claves de Google AI Studio empiezan por «AIza» y tienen 39 caracteres.
PATRON_CLAVE = re.compile(rb"AIza[0-9A-Za-z_\-]{35}")

_color = sys.stdout.isatty()
VERDE, ROJO, AMARILLO, NEGRITA, FIN = (
    ("\033[32m", "\033[31m", "\033[33m", "\033[1m", "\033[0m") if _color else ("",) * 5
)
errores: list[str] = []
avisos: list[str] = []


def ok(texto: str) -> None:
    print(f"  {VERDE}✔{FIN} {texto}")


def error(texto: str, ayuda: str = "") -> None:
    errores.append(texto)
    print(f"  {ROJO}✘{FIN} {texto}")
    if ayuda:
        print(f"      → {ayuda}")


def aviso(texto: str, ayuda: str = "") -> None:
    avisos.append(texto)
    print(f"  {AMARILLO}⚠{FIN} {texto}")
    if ayuda:
        print(f"      → {ayuda}")


def ejecutar(*comando: str) -> subprocess.CompletedProcess:
    return subprocess.run(comando, cwd=RAIZ, capture_output=True, text=True)


def comprobar_git() -> tuple[str, str]:
    """Repositorio limpio, en la rama esperada y publicado en origin. Devuelve (url, rama)."""
    print(f"\n{NEGRITA}1. Repositorio Git{FIN}")
    if ejecutar("git", "rev-parse", "--is-inside-work-tree").returncode != 0:
        error("Esto no es un repositorio Git.")
        return "", RAMA_ESPERADA

    rama = ejecutar("git", "branch", "--show-current").stdout.strip()
    if rama == RAMA_ESPERADA:
        ok(f"Rama actual: {rama}")
    else:
        aviso(
            f"Rama actual: «{rama}» (la guía usa «{RAMA_ESPERADA}»)",
            "En el formulario de Streamlit elige la rama que vayas a desplegar.",
        )

    sucios = [linea for linea in ejecutar("git", "status", "--porcelain").stdout.splitlines() if linea.strip()]
    if sucios and all(linea[3:].startswith("chroma_db/") for linea in sucios):
        error(
            "Solo cambia chroma_db/: ejecutar la app en local modifica chroma.sqlite3 sin cambiar los datos.",
            "Descártalo con `git restore chroma_db` (no hace falta commitearlo).",
        )
    elif sucios:
        error(
            "Hay cambios sin commitear: Streamlit despliega solo lo que está en GitHub.",
            "Revisa `git status`, haz commit y push.",
        )
    else:
        ok("Sin cambios pendientes de commit")

    remoto = ejecutar("git", "remote", "get-url", "origin").stdout.strip()
    url = ""
    coincidencia = re.search(r"github\.com[:/]+([^/]+)/(.+?)(?:\.git)?$", remoto)
    if coincidencia:
        url = f"https://github.com/{coincidencia.group(1)}/{coincidencia.group(2)}"
        ok(f"Remoto origin: {url}")
    else:
        error("El remoto «origin» no apunta a un repositorio de GitHub.", f"Remoto: {remoto!r}")

    if ejecutar("git", "fetch", "--quiet", "origin").returncode != 0:
        aviso("No se pudo consultar origin (¿sin conexión?); no se comprueba el push.")
    else:
        local = ejecutar("git", "rev-parse", "HEAD").stdout.strip()
        remoto_rama = ejecutar("git", "rev-parse", f"origin/{rama}").stdout.strip()
        if local and local == remoto_rama:
            ok(f"HEAD ({local[:7]}) coincide con origin/{rama}: todo está publicado")
        else:
            error(f"Tu rama local no coincide con origin/{rama}.", f"Ejecuta `git push origin {rama}`.")
    return url, rama


def comprobar_dependencias() -> None:
    """Cloud usa un único fichero de dependencias; con uv.lock presente, usa ese."""
    print(f"\n{NEGRITA}2. Dependencias (Cloud instalará desde uv.lock){FIN}")
    lock = RAIZ / "uv.lock"
    if not lock.is_file():
        error(
            "Falta uv.lock: Cloud trataría pyproject.toml como un proyecto Poetry.", "Ejecuta `uv lock` y haz commit."
        )
        return
    ok("uv.lock presente")

    if shutil.which("uv"):
        resultado = ejecutar("uv", "lock", "--check")
        if resultado.returncode == 0:
            ok("uv.lock sincronizado con pyproject.toml (`uv lock --check`)")
        else:
            error("uv.lock no está sincronizado con pyproject.toml.", "Ejecuta `uv lock` y haz commit.")
    else:
        aviso("`uv` no está instalado: no se puede comprobar la sincronización del lock.")

    texto = lock.read_text(encoding="utf-8")
    if re.search(r"^requires-python = \"==3\.12", texto, re.MULTILINE):
        ok("El lock exige Python 3.12")
    else:
        aviso("El lock no fija Python 3.12 exactamente.", "Revisa `requires-python`.")
    if len(re.findall(r"manylinux[^\"]*x86_64", texto)) > 0:
        ok("El lock incluye paquetes para Linux (el sistema de Cloud)")
    else:
        error("El lock no incluye paquetes para Linux.", "Cloud no podría instalarlo.")
    if (RAIZ / "requirements.txt").is_file():
        aviso(
            "Existe requirements.txt además de uv.lock: Cloud ignorará requirements.txt.",
            "Es normal; se conserva solo para quien use pip.",
        )


def comprobar_base_documental() -> None:
    print(f"\n{NEGRITA}3. Base documental (chroma_db/ debe ir en el repositorio){FIN}")
    from speclab.conocimiento.indexador import listar_markdown  # Mismo criterio que el indexador.

    esperados = len(listar_markdown())
    seguidos = ejecutar("git", "ls-files", "chroma_db").stdout.split()
    if any(f.endswith("chroma.sqlite3") for f in seguidos):
        ok(f"chroma_db/ está versionada ({len(seguidos)} ficheros)")
    else:
        error(
            "chroma_db/ no está en el repositorio: la app desplegada no tendría RAG.",
            "Comprueba que no esté en .gitignore, haz `git add chroma_db` y commit.",
        )
    try:
        from speclab.conocimiento.almacen import crear_cliente

        # Abrir ChromaDB modifica chroma.sqlite3 y ensuciaría el repositorio: se cuenta sobre una copia.
        with tempfile.TemporaryDirectory() as temporal:
            copia = Path(temporal) / "chroma_db"
            shutil.copytree(CHROMA_DB_PATH, copia)
            total = crear_cliente(copia).get_collection(COLLECTION_NAME).count()
        if total == esperados:
            ok(f"La colección «{COLLECTION_NAME}» tiene {total} documentos (= {esperados} .md del corpus)")
        else:
            error(
                f"La colección tiene {total} documentos y el corpus {esperados}.",
                f"Reindexa con `{COMANDO_INDEXAR}` y haz commit.",
            )
    except Exception as fallo:  # Colección ausente, chromadb no instalado, etc.
        error(f"No se pudo leer la colección: {fallo}", f"Ejecuta `{COMANDO_INDEXAR}`.")


def comprobar_secretos() -> None:
    print(f"\n{NEGRITA}4. Secretos{FIN}")
    seguidos = ejecutar("git", "ls-files", "-z").stdout.split("\0")
    if ".env" in seguidos:
        error("El fichero .env está versionado.", "Ejecuta `git rm --cached .env`, haz commit y rota la clave.")
    else:
        ok(".env no está versionado")
    encontrados = []
    for nombre in filter(None, seguidos):
        ruta = RAIZ / nombre
        if ruta.is_file() and PATRON_CLAVE.search(ruta.read_bytes()):
            encontrados.append(nombre)
    if encontrados:
        error(
            "Parece haber una clave de Google en: " + ", ".join(encontrados),
            "Elimínala del historial y rota la clave en https://aistudio.google.com/apikey",
        )
    else:
        ok("Ningún fichero versionado contiene una clave de Google")
    ok("No hace falta configurar secretos en Streamlit: cada visitante escribe su clave en la barra lateral")


def comprobar_app() -> None:
    print(f"\n{NEGRITA}5. Aplicación{FIN}")
    if (RAIZ / FICHERO_APP).is_file():
        ok(f"Fichero principal: {FICHERO_APP}")
    else:
        error(f"No existe {FICHERO_APP}.")


def imprimir_instrucciones(url_repo: str, rama: str) -> None:
    app_github = f"{url_repo}/blob/{rama}/{FICHERO_APP}" if url_repo else ""
    print(f"\n{NEGRITA}{'=' * 70}\nDESPLIEGUE EN STREAMLIT COMMUNITY CLOUD\n{'=' * 70}{FIN}")
    print("Streamlit no ofrece CLI ni API oficial: el último paso se hace en su web (≈2 min).\n")
    print("  1. Abre Streamlit Community Cloud e inicia sesión con GitHub:")
    print(f"       {STREAMLIT_URL}")
    print("  2. Si el repositorio es privado, autoriza el acceso cuando Streamlit lo pida")
    if url_repo:
        print("     (y comprueba que el profesor puede ver el repo):")
        print(f"       {url_repo}/settings")
    print("  3. Pulsa «Create app» → «Deploy a public app from GitHub» y rellena el formulario:\n")
    print(f"       Repository : {url_repo.replace('https://github.com/', '') or '<usuario>/<repo>'}")
    print(f"       Branch     : {rama}")
    print(f"       Main file  : {FICHERO_APP}")
    if app_github:
        print(f"       (o pega la URL del fichero, si el formulario lo ofrece: {app_github})")
    print("\n  4. Abre «Advanced settings» y elige:")
    print(f"       Python version : {PYTHON_ESPERADO}   (obligatorio: el uv.lock exige 3.12)")
    print("       Secrets        : déjalo vacío")
    print("  5. Pulsa «Deploy». La primera instalación puede tardar varios minutos")
    print("     (unstructured es pesado). Panel de tus apps y logs de arranque:")
    print(f"       {STREAMLIT_URL}")
    print("\n  Después de desplegar:")
    print("     · Abre la app, escribe tu clave de Google en la barra lateral y recorre el flujo")
    print("       (idea → PRD → documento técnico → descargas).")
    print("     · Verás «Base documental lista» en la barra lateral si chroma_db/ se cargó.")
    print("     · Cada `git push` a la rama desplegada actualiza la app automáticamente.")
    print("     · Entrega en Blackboard: URL del repositorio, URL de la app (*.streamlit.app) y vídeo.")


def main() -> int:
    print(f"{NEGRITA}Comprobación previa al despliegue — SpecLab{FIN}")
    url_repo, rama = comprobar_git()
    comprobar_dependencias()
    comprobar_base_documental()
    comprobar_secretos()
    comprobar_app()

    print(f"\n{NEGRITA}Resumen{FIN}: {len(errores)} error(es), {len(avisos)} aviso(s)")
    if errores:
        print(f"{ROJO}No despliegues todavía: corrige los puntos marcados con ✘ y vuelve a ejecutar.{FIN}")
        return 1
    print(f"{VERDE}Todo listo para desplegar.{FIN}")
    imprimir_instrucciones(url_repo, rama)
    return 0


if __name__ == "__main__":
    sys.exit(main())
