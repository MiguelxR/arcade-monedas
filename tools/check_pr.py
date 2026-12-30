"""Comprueba que una PR solo contiene lo que aprobó el mantenedor.

Uso: python tools/check_pr.py <número de PR> <commit> [<base>]
El CI lo ejecuta desde main, nunca desde la PR: quien la escribe no puede cambiar este archivo ni
la especificación con los que se le mide. La base es origin/main si no se indica otra.
"""

import json
import re
import subprocess
import sys

REPO = "MiguelxR/arcade-monedas"
MAINTAINER = "MiguelxR"
# El mantenedor aprueba la PR con este texto al principio de su revisión.
EXCEPTION = "sin especificación"


def allowed_files(spec: str) -> set[str]:
    """Rutas de la lista «Archivos que se pueden tocar» de una especificación."""
    section = spec.partition("Archivos que se pueden tocar:")[2].partition("\n## ")[0]
    return set(re.findall(r"^- `([^`]+)`", section, re.MULTILINE))


def criteria_tests(spec: str) -> dict[str, list[str]]:
    """Tests que nombra la última columna de cada criterio."""
    rows = re.findall(r"^\| (C-\d+) \|.*\|([^|]*)\|\s*$", spec, re.MULTILINE)
    return {criterion: re.findall(r"`(test_\w+)`", cell) for criterion, cell in rows}


def spec_problems(spec: str) -> list[str]:
    """Una especificación ilegible para este control bloquearía después su PR de código."""
    problems = [] if allowed_files(spec) else ["no hay lista «Archivos que se pueden tocar:»"]
    tests = criteria_tests(spec)
    if not tests:
        problems.append("no hay criterios C-N")
    return problems + [f"{name} no nombra su test" for name, found in tests.items() if not found]


def code_problems(files: list[str], spec: str, tests: set[str]) -> list[str]:
    allowed = allowed_files(spec)
    problems = [f"{file} no está en la lista de la especificación"
                for file in files if file.removesuffix(".uid") not in allowed]
    return problems + [f"{criterion}: no existe {name} en tests/"
                       for criterion, names in criteria_tests(spec).items()
                       for name in names if name not in tests]


def maintainer_exception(reviews: list[dict], commit: str) -> bool:
    """Solo vale una aprobación suya, de este commit y cuyo texto nadie ha editado."""
    return any(review["author"]["login"] == MAINTAINER and review["state"] == "APPROVED"
               and review["commit"]["oid"] == commit and not review["includesCreatedEdit"]
               and review["body"].strip().lower().startswith(EXCEPTION)
               for review in reviews)


def git(*arguments: str, missing_ok: bool = False) -> str:
    result = subprocess.run(["git", *arguments], capture_output=True, encoding="utf-8")
    if result.returncode and not missing_ok:
        sys.exit(f"FALLA  git {arguments[0]}: {result.stderr.strip()}")
    return result.stdout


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
        found = git("grep", "-h", "^func test_", commit, "--", "tests/*.gd", missing_ok=True)
        return kind, code_problems(files, spec, set(re.findall(r"^func (\w+)", found, re.MULTILINE)))

    if maintainer_exception(pull["reviews"], commit):
        return "sin especificación, aceptada por el mantenedor", []
    return "sin especificación", [
        f"la decide @{MAINTAINER}: aprobar este commit con una revisión que empiece por "
        "«Sin especificación» y relanzar este control"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    number, commit, base = [*sys.argv[1:], "origin/main"][:3]
    # El cuerpo de la PR no es de confianza: solo se lee aquí, nunca llega a un comando.
    pull = json.loads(subprocess.run(
        ["gh", "pr", "view", number, "-R", REPO, "--json", "body,reviews"],
        check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout)
    kind, problems = check(pull, commit, base)
    print(f"{'FALLA ' if problems else 'OK    '} PR #{number}: {kind}")
    for problem in problems:
        print(f"  - {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
