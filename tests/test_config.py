"""Versión del proyecto: se lee de pyproject.toml, la única fuente."""

import tomllib

from speclab import config
from speclab.config import leer_version


def test_version_coincide_con_pyproject():
    proyecto = tomllib.loads((config.DIRECTORIO / "pyproject.toml").read_text(encoding="utf-8"))
    assert config.VERSION == proyecto["project"]["version"]


def test_version_desconocida_si_falta_o_esta_mal(tmp_path):
    assert leer_version(tmp_path / "no_existe.toml") == "desconocida"
    roto = tmp_path / "pyproject.toml"
    roto.write_text("[project\nversion = ")
    assert leer_version(roto) == "desconocida"
    sin_version = tmp_path / "otro.toml"
    sin_version.write_text('[project]\nname = "x"\n')
    assert leer_version(sin_version) == "desconocida"


def test_leer_env_ignora_comentarios_y_quita_comillas(tmp_path):
    from speclab.entorno import leer_env

    archivo = tmp_path / ".env"
    archivo.write_text("# comentario\n\nCLAVE=\"abc=1\"\nOTRA = 'x'\nSIN_IGUAL\n#GOOGLE_API_KEY=no\n")
    assert leer_env(archivo) == {"CLAVE": "abc=1", "OTRA": "x"}
    assert leer_env(tmp_path / "no_existe") == {}
