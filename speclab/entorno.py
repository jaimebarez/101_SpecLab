"""Lectura de ficheros .env, sin efectos al importarse.

La usan `config` (que carga .env en el entorno al importarse) y `tests/conftest.py` (que
necesita leer la clave sin cargarla, antes de importar `config`).
"""

from pathlib import Path


def leer_env(archivo: Path) -> dict[str, str]:
    """Variables `NOMBRE=valor` de un .env; ignora líneas vacías y comentarios y quita comillas."""
    variables: dict[str, str] = {}
    if not archivo.is_file():
        return variables
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        nombre, valor = linea.split("=", 1)
        variables[nombre.strip()] = valor.strip().strip('"').strip("'")
    return variables
