"""Lo que check_pr.py necesita saber de este proyecto. En otro repositorio se escribe de nuevo."""

import re

from check import TEXT_OR_COMMENT

MAINTAINER = "MiguelxR"
# Prefijo de las issues en Linear: la issue N es la ARC-N.
LINEAR_TEAM = "ARC"
# Lo que valida el trabajo del agente. Solo cambia en una PR sin especificación.
PROTECTED = (".github/", "tools/", "addons/", ".claude/", "AGENTS.md", "CLAUDE.md",
             ".gutconfig.json", "requirements-dev.txt")
# Patrones de git de los archivos que ejecuta GUT, según .gutconfig.json.
TEST_FILES = [":(glob)tests/**/test_*.gd"]


def tests_in(path: str, source: str) -> list[tuple[str, str]]:
    """Nombre y contenido de cada test de un archivo.

    El nombre es el que devuelve cited_tests; si puede repetirse en otro archivo, debe incluir la
    ruta. El contenido cambia con todo lo que altere el test, también si se desactiva desde fuera.
    """
    # Un test metido en un texto no se ejecuta: en una sola línea, no parece una función.
    code = TEXT_OR_COMMENT.sub(lambda match: (match[1] or "").replace("\n", "\\n"), source)
    # Los comentarios y las líneas vacías no cuentan como cambio.
    code = "\n".join(line.rstrip() for line in code.split("\n") if line.strip())
    # Una función acaba en la siguiente línea sin sangría que no cierre un paréntesis.
    functions = re.findall(r"^func test_.*(?:\n[\s)\]}].*)*", code, re.MULTILINE)
    # Sin la ruta: mover un test a otro archivo no es cambiarlo.
    return [(re.match(r"func (\w+)", function)[1], function) for function in functions]


def cited_tests(text: str) -> list[str]:
    """Tests que nombra un trozo de una especificación."""
    return re.findall(r"`(test_\w+)`", text)


def main_file(file: str) -> str:
    """El archivo al que acompaña otro, o él mismo. Permitir uno permite sus acompañantes."""
    return file.removesuffix(".uid")
