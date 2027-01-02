"""Lo que check_pr.py, veredicto.py, revision.py y verificado.py necesitan saber de este proyecto.

En otro repositorio se escribe de nuevo.
"""

import re

from check import TEXT_OR_COMMENT

MAINTAINER = "MiguelxR"
# App de GitHub que publica los informes de /revisar y /verificar. Solo puede leer y comentar.
VERIFIER = "miguelxr-verificador"
# Prefijo de las issues en Linear: la issue N es la ARC-N.
LINEAR_TEAM = "ARC"
# Lo que valida el trabajo del agente. Solo cambia en una PR sin especificación.
PROTECTED = (".github/", "tools/", "addons/", ".claude/", "AGENTS.md", "CLAUDE.md",
             ".gutconfig.json", "requirements-dev.txt")
# Patrones de git de los archivos que ejecuta GUT, según .gutconfig.json.
TEST_FILES = [":(glob)tests/**/test_*.gd"]
# Documentos con las reglas, y cómo es en cada uno la fila de una issue.
RULE_FILES = {
    "docs/domain-rules.md":
        r"\| (?P<rule>R-\d+) \|(?P<text>[^|]+)\| (?P<state>[^|]+) \| (?P<issue>\d+) \|",
    "docs/issues.md": r"\| (?P<issue>\d+) \|(?:[^|]+\|){4}",
}

# Lo que los criterios de mantenibilidad de veredicto.py quieren decir aquí.
MAINTAINABILITY = {
    "M-2": "Las reglas del juego van en logic/: un valor o una condición que decide puntos, vidas, "
           "tiempo o velocidad no va en scenes/, que solo conecta nodos con logic/.",
    "M-4": "Una función que solo llaman los tests pasa calidad.py.",
    "M-5": "En _process y _physics_process, calidad.py no ve lo que se crea dentro de un if ni los "
           "bucles sobre listas que crecen; rendimiento.py, solo lo que ocurre en sus partidas. Un nodo "
           "que se quita necesita queue_free().",
}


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


def rules_in(path: str, source: str, issue: str,
             others: frozenset[str] = frozenset()) -> tuple[list[str], dict[str, str], list[str]]:
    """Separa un documento de reglas: las demás líneas, las filas de la issue por nombre y lo que
    impide aprobarlas.

    Las reglas de otras issues que se nombran en others van en las filas y también, sin su texto, en las
    demás líneas: así se ve si cambia algo más que el texto."""
    rest, rows, problems, in_table = [], {}, [], False
    for line in source.split("\n"):
        # Fuera de la tabla, una fila es solo texto.
        in_table = line.startswith("|---") or in_table and line.startswith("|")
        row = re.fullmatch(RULE_FILES[path], line) if in_table else None
        cells = row.groupdict() if row else {}
        if cells.get("issue") != issue and cells.get("rule") not in others:
            rest.append(line)
            continue
        name = cells.get("rule", f"la fila {issue} de {path}")
        if name in rows or any(other.startswith(f"| {name} |") for other in source.split("\n")
                               if other != line):
            problems.append(f"{name} está repetida en {path}")
        if cells["issue"] != issue:
            rest.append(f"| {name} | … | {cells['state']} | {cells['issue']} |")
        elif name in others:
            problems.append(f"{name} es de la issue {issue}: quítala de «Otras reglas»")
        if cells.get("state", "Confirmada") != "Confirmada":
            problems.append(f"{name} no está «Confirmada»")
        rows[name] = line
    return rest, rows, problems


def main_file(file: str) -> str:
    """El archivo al que acompaña otro, o él mismo. Permitir uno permite sus acompañantes."""
    return file.removesuffix(".uid")
