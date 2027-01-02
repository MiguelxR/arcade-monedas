"""Comprueba que una PR solo contiene lo que aprobó el mantenedor.

Uso: python tools/check_pr.py <número de PR | descripción.md> <commit> [<base>]
Con un archivo, comprueba una PR que aún no existe: su descripción, el commit y la rama actual.
El CI lo ejecuta desde main, nunca desde la PR: quien la escribe no puede cambiar este archivo ni
la especificación con los que se le mide. La base es origin/main si no se indica otra.

Es igual en todos los proyectos: lo propio de cada uno está en tecnologia.py.
"""

import difflib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import tecnologia

# El mantenedor aprueba la PR con este texto al principio de su revisión.
EXCEPTION = "sin especificación"
SPEC_FILE = re.compile(r"specs/(\d+)/spec\.md")
# Palabras que enlazan una issue, según https://linear.app/docs/github.
LINK_WORDS = (
    "close|closes|closed|closing|fix|fixes|fixed|fixing|resolve|resolves|resolved|resolving|"
    "complete|completes|completed|completing|implement|implements|implemented|implementing|"
    "linear issue|ref|refs|references|part of|contributes to|toward|towards|relates to|related to")


def allowed_files(spec: str) -> set[str]:
    """Rutas de la lista «Archivos que se pueden tocar» de una especificación."""
    section = spec.partition("Archivos que se pueden tocar:")[2].partition("\n## ")[0]
    return set(re.findall(r"^- `([^`]+)`", section, re.MULTILINE))


def criteria_tests(spec: str) -> dict[str, list[str]]:
    """Tests que nombra la última columna de cada criterio."""
    rows = re.findall(r"^\| (C-\d+) \|.*\|([^|]*)\|\s*$", spec, re.MULTILINE)
    return {criterion: tecnologia.cited_tests(cell) for criterion, cell in rows}


def issue_number(body: str) -> str | None:
    """Issue que cita la descripción de una PR. En la vía rápida no hay."""
    found = re.match(r"\*\*Issue:\*\* (\d+)\.", body)
    return found[1] if found else None


def other_rules(body: str) -> frozenset[str]:
    """Reglas de otras issues cuyo texto cambia también la PR, según su descripción."""
    lines = re.findall(r"^\*\*Otras reglas:\*\*(.*)$", body, re.MULTILINE)
    return frozenset(name.strip() for name in ",".join(lines).split(",") if name.strip())


def link_problems(pull: dict, word: str, issue: str | None) -> list[str]:
    """La PR de una issue la enlaza una vez en Linear, en su propia línea. Las demás, ninguna."""
    body, problems = pull["body"], []
    if issue:
        link = f"{word} {tecnologia.LINEAR_TEAM}-{issue}"
        body, found = re.subn(rf"^{link}\s*$", "", body, count=1, flags=re.MULTILINE)
        if not found:
            problems = [f"falta el enlace de Linear: pon «{link}» solo en una línea de la descripción"]
    # Sobra cualquier otra mención de este equipo, y las de otro si llevan una palabra o son una URL.
    number = r"-(?:\d+|new\b)"
    url = rf"linear\.app/[\w-]+/issue/\w+{number}"
    any_issue = rf"(?:(?:https?://)?{url}(?:/[\w-]*)?|[a-z]\w*{number})"
    extra = re.compile(
        rf"\b(?:{LINK_WORDS})[\s:*_`\[<]+{any_issue}(?:(?:[\s,&]|and\b)+{any_issue})*"
        rf"|{url}|(?<![^\W_]){tecnologia.LINEAR_TEAM}{number}", re.IGNORECASE)
    # Linear también enlaza por el nombre de la rama.
    return problems + [f"sobra «{match[0]}» en {place}: Linear puede enlazar otra issue o cambiar su "
                       "estado"
                       for place, text in [("el título", pull["title"]), ("la descripción", body),
                                           ("el nombre de la rama", pull["headRefName"])]
                       for match in extra.finditer(text)]


def interpretations(spec: str) -> str:
    """La sección donde están las interpretaciones que se aprueban al fusionar."""
    return spec.partition("\n## Riesgos y preguntas abiertas\n")[2].partition("\n## ")[0]


def identifiers(spec: str) -> list[str]:
    """Lo que obliga: los criterios, C-N, y las interpretaciones numeradas, I-N."""
    numbers = re.findall(r"^ {0,2}(\d+)[.)] ", interpretations(spec), re.MULTILINE)
    return (re.findall(r"^\| (C-\d+) \|", spec, re.MULTILINE)
            + [f"I-{int(number)}" for number in numbers])


def repeated(spec: str) -> list[str]:
    return [f"{name} está repetido" for name, count in Counter(identifiers(spec)).items() if count > 1]


def identifier_problems(spec: str) -> list[str]:
    """Lo que veredicto.py no vería, y nadie tendría que comprobar."""
    section = interpretations(spec)
    problems = [] if section else ["no hay sección «## Riesgos y preguntas abiertas»"]
    # Una lista sin números o un párrafo que empieza en negrita, como las numeradas.
    problems += [f"interpretación sin numerar: «{line.strip()}»; si es un riesgo, escríbelo en un "
                 "párrafo que empiece por «Riesgo:»"
                 for line in re.findall(r"^ {0,2}(?:[-*+] |\*\*|Interpretación).*", section, re.MULTILINE)]
    return problems + repeated(spec)


def spec_problems(spec: str) -> list[str]:
    """Una especificación ilegible para este control bloquearía después su PR de código."""
    allowed = allowed_files(spec)
    problems = [] if allowed else ["no hay lista «Archivos que se pueden tocar:»"]
    problems += [f"{file} valida tu trabajo: quítalo de la lista; ese cambio va en otra PR, sin "
                 "especificación"
                 for file in sorted(allowed) if file.startswith(tecnologia.PROTECTED)]
    problems += [f"{file} tiene las reglas: quítalo de la lista; una PR de código no las cambia"
                 for file in sorted(allowed & set(tecnologia.RULE_FILES))]
    tests = criteria_tests(spec)
    if not tests:
        problems.append("no hay criterios C-N")
    problems += [f"{name} no nombra su test" for name, found in tests.items() if not found]
    return problems + identifier_problems(spec)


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


def rule_changes(issue: str, others: frozenset[str], common: str,
                 commit: str) -> tuple[str, list[str]]:
    """Las reglas que cambian, para nombrarlas, y lo que impide aprobarlas."""
    changes, problems, unchanged = [], [], set(others)
    for file in tecnologia.RULE_FILES:
        (old_rest, old, _), (rest, new, found) = [
            tecnologia.rules_in(file, git("show", f"{version}:{file}", missing_ok=True), issue,
                                others)
            for version in (common, commit)]
        for name in sorted(old | new):
            if old.get(name) != new.get(name):
                action = "nueva" if name not in old else "cambia" if name in new else "desaparece"
                changes.append(f"{name} ({action}{', de otra issue' if name in others else ''})")
                unchanged.discard(name)
        # Las dos primeras líneas de unified_diff son la cabecera.
        lines = [*difflib.unified_diff(old_rest, rest, n=0, lineterm="")][2:]
        problems += found + [f"{file}: solo pueden cambiar las filas de la issue {issue} y el texto de las "
                             f"que nombra «**Otras reglas:**», no «{line}»"
                             for line in lines if not line.startswith("@@")]
    problems += [f"{name} está en «Otras reglas» y no cambia" for name in sorted(unchanged)]
    return ", ".join(changes) or "ninguna cambia", problems


def code_problems(files: list[str], spec: str, tests: set[str]) -> list[str]:
    allowed = allowed_files(spec)
    problems = [f"{file} no está en la lista de la especificación"
                for file in files if tecnologia.main_file(file) not in allowed]
    problems += [f"{file} tiene las reglas: una PR de código no las cambia"
                 for file in files if file in tecnologia.RULE_FILES]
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
    issue = issue_number(pull["body"])
    # El punto común: la PR no responde de lo que otra cambió después en main.
    common = git("merge-base", base, commit).strip()
    rules = any(file in tecnologia.RULE_FILES for file in files)
    others = [file for file in files if file not in tecnologia.RULE_FILES]
    spec_file = SPEC_FILE.fullmatch(others[0]) if len(others) == 1 else None
    if rules and not issue:
        spec_file = None  # No se sabe qué reglas puede cambiar: decide el mantenedor.
    only_rules = issue and rules and not others
    others_named = other_rules(pull["body"])
    links = link_problems(pull, "Part of" if spec_file or only_rules else "Fixes", issue)
    if spec_file or only_rules:
        kind = "especificación"
        if issue and (rules or others_named):
            changes, problems = rule_changes(issue, others_named, common, commit)
            links += problems
            kind = "reglas" if only_rules else "especificación y reglas"
            kind += f" de la issue {issue}: {changes}"
        if only_rules:
            return kind, links + [f"falta la especificación: añade specs/{issue}/spec.md a esta PR "
                                  f"con /especificar {issue}"]
        if issue != spec_file[1]:
            links.append(f"«**Issue:**» debe empezar por «{spec_file[1]}.», como la especificación")
        return kind, links + spec_problems(git("show", f"{commit}:{others[0]}", missing_ok=True))

    if issue:
        path = f"specs/{issue}/spec.md"
        if path in files:
            links.append(f"{path} va en una PR que, además, solo puede cambiar "
                         f"{' y '.join(tecnologia.RULE_FILES)}")
        kind = f"código de la issue {issue}"
        spec = git("show", f"{base}:{path}", missing_ok=True)
        if not spec:
            return kind, links + [f"{path} no está en main; si la PR no implementa la issue, quita "
                                  "su número de «Issue:» y decide el mantenedor"]
        before = tests_at(common)
        if test_files(common) and not before:
            return kind, ["tecnologia.py no reconoce ningún test en los archivos de tests de la base"]
        after = tests_at(commit)
        latest = git("log", "-1", "--format=%H", base, "--", path).strip()
        return kind, (links + citation_problems(pull["body"], path, latest)
                      + code_problems(files, spec, {name for name, _ in after})
                      + changed_tests(before, after, spec))

    if maintainer_exception(pull["reviews"], commit):
        return "sin especificación, aceptada por el mantenedor", links
    return "sin especificación", links + [
        f"la decide @{tecnologia.MAINTAINER}: aprobar este commit con una revisión que empiece por "
        "«Sin especificación» y relanzar este control"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    number, commit, base = [*sys.argv[1:], "origin/main"][:3]
    # El cuerpo de la PR no es de confianza: solo se lee aquí, nunca llega a un comando.
    # En el CI, GITHUB_REPOSITORY dice cuál es el repositorio; en local lo deduce gh.
    repository = os.environ.get("GITHUB_REPOSITORY")
    if number.isdigit():
        pull = json.loads(subprocess.run(
            ["gh", "pr", "view", number, *(["-R", repository] if repository else []),
             "--json", "title,body,headRefName,reviews"],
            check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout)
    else:
        pull = {"title": "", "body": Path(number).read_text(encoding="utf-8-sig"), "reviews": [],
                "headRefName": git("branch", "--show-current").strip()}
    kind, problems = check(pull, commit, base)
    print(f"{'FALLA ' if problems else 'OK    '} {'PR #' if number.isdigit() else ''}{number}: {kind}")
    for problem in problems:
        print(f"  - {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
