"""Comprueba que una PR solo contiene lo que aprobó el mantenedor.

Uso: python tools/check_pr.py <número de PR> <commit> [<base>]
El CI lo ejecuta desde main, nunca desde la PR: quien la escribe no puede cambiar este archivo ni
la especificación con los que se le mide. La base es origin/main si no se indica otra.

Es igual en todos los proyectos: lo propio de cada uno está en tecnologia.py.
"""

import json
import os
import re
import subprocess
import sys
from collections import Counter

import tecnologia

# El mantenedor aprueba la PR con este texto al principio de su revisión.
EXCEPTION = "sin especificación"


def allowed_files(spec: str) -> set[str]:
    """Rutas de la lista «Archivos que se pueden tocar» de una especificación."""
    section = spec.partition("Archivos que se pueden tocar:")[2].partition("\n## ")[0]
    return set(re.findall(r"^- `([^`]+)`", section, re.MULTILINE))


def criteria_tests(spec: str) -> dict[str, list[str]]:
    """Tests que nombra la última columna de cada criterio."""
    rows = re.findall(r"^\| (C-\d+) \|.*\|([^|]*)\|\s*$", spec, re.MULTILINE)
    return {criterion: tecnologia.cited_tests(cell) for criterion, cell in rows}


def spec_problems(spec: str) -> list[str]:
    """Una especificación ilegible para este control bloquearía después su PR de código."""
    allowed = allowed_files(spec)
    problems = [] if allowed else ["no hay lista «Archivos que se pueden tocar:»"]
    problems += [f"{file} valida tu trabajo: quítalo de la lista; ese cambio va en otra PR, sin "
                 "especificación"
                 for file in sorted(allowed) if file.startswith(tecnologia.PROTECTED)]
    tests = criteria_tests(spec)
    if not tests:
        problems.append("no hay criterios C-N")
    return problems + [f"{name} no nombra su test" for name, found in tests.items() if not found]


def changed_tests(before: Counter[tuple[str, str]], after: Counter[tuple[str, str]],
                  spec: str) -> list[str]:
    """Tests existentes que cambian o desaparecen."""
    named = set(tecnologia.cited_tests(spec))
    return [f"{name} ya existía y cambia o desaparece sin que la especificación lo nombre: déjalo "
            "como estaba o pide que se corrija la especificación"
            for name in sorted({name for name, _ in before - after} - named)]


def citation_problems(body: str, path: str, latest: str) -> list[str]:
    cited = re.search(r"^\*\*Especificación \(commit\):\*\* `?(\w+)", body, re.MULTILINE)
    if cited and cited[1] == latest:
        return []
    return [f"la PR no cita el último commit de {path}: comprueba que cumple esa versión, pon "
            f"{latest} en «Especificación (commit):» y relanza este control"]


def code_problems(files: list[str], spec: str, tests: set[str]) -> list[str]:
    allowed = allowed_files(spec)
    problems = [f"{file} no está en la lista de la especificación"
                for file in files if tecnologia.main_file(file) not in allowed]
    return problems + [f"{criterion}: no existe {name}"
                       for criterion, names in criteria_tests(spec).items()
                       for name in names if name not in tests]


def maintainer_exception(reviews: list[dict], commit: str) -> bool:
    """Solo vale una aprobación suya, de este commit y cuyo texto nadie ha editado."""
    return any(review["author"]["login"] == tecnologia.MAINTAINER and review["state"] == "APPROVED"
               and review["commit"]["oid"] == commit and not review["includesCreatedEdit"]
               and review["body"].strip().lower().startswith(EXCEPTION)
               for review in reviews)


def git(*arguments: str, missing_ok: bool = False) -> str:
    result = subprocess.run(["git", *arguments], capture_output=True, encoding="utf-8")
    if result.returncode and not missing_ok:
        sys.exit(f"FALLA  git {arguments[0]}: {result.stderr.strip()}")
    return result.stdout


def test_files(commit: str) -> list[str]:
    """Archivos de tests, como «commit:ruta»."""
    return git("grep", "-l", "-z", "", commit, "--", *tecnologia.TEST_FILES,
               missing_ok=True).split("\0")[:-1]


def tests_at(commit: str) -> Counter[tuple[str, str]]:
    """Nombre y contenido de cada test."""
    return Counter(test for file in test_files(commit)
                   for test in tecnologia.tests_in(file.partition(":")[2], git("show", file)))


def check(pull: dict, commit: str, base: str) -> tuple[str, list[str]]:
    """Devuelve el tipo de PR y sus problemas."""
    # Sin --no-renames, mover un archivo ocultaría la ruta de origen.
    diff = git("diff", "--name-only", "--no-renames", "-z", f"{base}...{commit}")
    files = diff.split("\0")[:-1]
    if len(files) == 1 and re.fullmatch(r"specs/\d+/spec\.md", files[0]):
        return "especificación", spec_problems(git("show", f"{commit}:{files[0]}", missing_ok=True))

    issue = re.match(r"\*\*Issue:\*\* (\d+)\.", pull["body"])
    if issue:
        path = f"specs/{issue[1]}/spec.md"
        kind = f"código de la issue {issue[1]}"
        spec = git("show", f"{base}:{path}", missing_ok=True)
        if not spec:
            return kind, [f"{path} no está en main; si la PR no implementa la issue, quita su "
                          "número de «Issue:» y decide el mantenedor"]
        # El punto común: la PR no responde de los tests que otra cambió después en main.
        common = git("merge-base", base, commit).strip()
        before = tests_at(common)
        if test_files(common) and not before:
            return kind, ["tecnologia.py no reconoce ningún test en los archivos de tests de la base"]
        after = tests_at(commit)
        latest = git("log", "-1", "--format=%H", base, "--", path).strip()
        return kind, (citation_problems(pull["body"], path, latest)
                      + code_problems(files, spec, {name for name, _ in after})
                      + changed_tests(before, after, spec))

    if maintainer_exception(pull["reviews"], commit):
        return "sin especificación, aceptada por el mantenedor", []
    return "sin especificación", [
        f"la decide @{tecnologia.MAINTAINER}: aprobar este commit con una revisión que empiece por "
        "«Sin especificación» y relanzar este control"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    number, commit, base = [*sys.argv[1:], "origin/main"][:3]
    # El cuerpo de la PR no es de confianza: solo se lee aquí, nunca llega a un comando.
    # En el CI, GITHUB_REPOSITORY dice cuál es el repositorio; en local lo deduce gh.
    repository = os.environ.get("GITHUB_REPOSITORY")
    pull = json.loads(subprocess.run(
        ["gh", "pr", "view", number, *(["-R", repository] if repository else []),
         "--json", "body,reviews"],
        check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout)
    kind, problems = check(pull, commit, base)
    print(f"{'FALLA ' if problems else 'OK    '} PR #{number}: {kind}")
    for problem in problems:
        print(f"  - {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
