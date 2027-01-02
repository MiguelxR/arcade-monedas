"""Decide si una PR cumple la revisión independiente: una especificación necesita el informe de /revisar,
y lo demás, también los controles y las instrucciones, el de /verificar. Solo se libran los documentos.

Uso: python tools/verificado.py <número de PR> <commit>

Escribe el motivo en una línea y termina en 0 si se puede fusionar, o en 1 si no. El CI lo ejecuta
desde main, nunca desde la PR. Decide por los archivos que cambian y no por la descripción. Si algo
falla, termina en error sin escribir ningún motivo.

Es igual en todos los proyectos: lo propio de cada uno está en tecnologia.py.
"""

import json
import os
import re
import sys

import tecnologia
from check_pr import SPEC_FILE
from veredicto import CLEAN, VERDICTS, gh, heading, is_code


def read_report(skill: str, comment: dict) -> tuple[str, str] | None:
    """Veredicto y commit de un informe válido de esa skill: de la App, sin editar y con su primera
    línea exacta."""
    if (comment["user"] or {}).get("login") != f"{tecnologia.VERIFIER}[bot]":
        return None
    if comment["created_at"] != comment["updated_at"]:
        return None
    first = (comment["body"] or "").partition("\n")[0]
    commit = first[-40:]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        return None
    return next(((verdict, commit) for verdict in VERDICTS
                 if first == heading(skill, verdict, commit)), None)


def report_problem(skill: str, changed: str, number: str, commit: str, comments: list[dict]) -> str:
    """Por qué no basta el último informe de esa skill, o nada si basta."""
    # La API los da del más antiguo al más reciente.
    reports = [report for comment in comments if (report := read_report(skill, comment))]
    if not reports:
        return f"Cambia {changed} y no hay informe de la App: ejecuta /{skill} {number}."
    verdict, checked = reports[-1]
    if checked != commit:
        return f"El último informe de /{skill} es de otro commit, {checked[:7]}: ejecuta /{skill} {number}."
    if verdict != CLEAN:
        return (f"El informe de /{skill} dice {verdict}: resuelve lo que indica y "
                f"ejecuta /{skill} {number}.")
    return ""


def decide(number: str, commit: str, pull: dict, files: list[dict],
           comments: list[dict]) -> tuple[bool, str]:
    """Si se puede fusionar, y el motivo con lo que hay que hacer. GitHub admite 140 caracteres."""
    head = pull["head"]["sha"]
    if commit != head:
        return False, f"Este commit ya no es el último de la PR: mira el control de {head[:7]}."
    # El estado es del commit, no de la PR: con otra base, el código quedaría fuera de la comparación
    # y ese verde valdría también para una PR contra main con el mismo commit.
    main_branch = pull["base"]["repo"]["default_branch"]
    if pull["base"]["ref"] != main_branch:
        return False, f"La PR no va contra {main_branch}: cambia su base y escribe un comentario."
    # Al mover un archivo cuenta también la ruta antigua.
    paths = [file[key] for file in files for key in ("filename", "previous_filename") if key in file]
    needed = {}
    if any(map(SPEC_FILE.fullmatch, paths)):
        needed["revisar"] = "una especificación"
    if any(map(is_code, paths)):
        needed["verificar"] = "algo más que documentos"
    if not needed:
        return True, "Solo cambia documentos: no necesita ningún informe."
    for skill, changed in needed.items():
        if problem := report_problem(skill, changed, number, commit, comments):
            return False, problem
    names = " y el de ".join(f"/{skill}" for skill in needed)
    return True, f"Este commit no tiene bloqueos, según el último informe de {names}."


def pages(path: str) -> list[dict]:
    """La lista completa: «gh pr view --json files» se queda en 100."""
    return [item for page in json.loads(gh("api", "--paginate", "--slurp", f"{path}?per_page=100"))
            for item in page]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    number, commit = sys.argv[1:]
    # En el CI, GITHUB_REPOSITORY dice cuál es el repositorio; en local lo deduce gh.
    repository = f"repos/{os.environ.get('GITHUB_REPOSITORY', '{owner}/{repo}')}"
    pull = json.loads(gh("api", f"{repository}/pulls/{number}"))
    files = pages(f"{repository}/pulls/{number}/files")
    # La API da 3000 como máximo: lo que necesita informe podría estar en los que faltan.
    if len(files) != pull["changed_files"]:
        sys.exit(f"FALLA  GitHub da {len(files)} de los {pull['changed_files']} archivos de la PR")
    passed, reason = decide(number, commit, pull, files,
                            pages(f"{repository}/issues/{number}/comments"))
    print(reason)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
