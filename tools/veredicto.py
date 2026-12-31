"""Calcula el veredicto de /verificar, escribe su informe y lo publica en la PR.

Uso: python tools/veredicto.py <número de PR> <commit verificado> <respuestas.toml> [--mostrar]

Quien verifica responde por cada criterio (C-N) y cada interpretación numerada (I-N) de la
especificación que hay en origin/main. El veredicto no se escribe: sale de las respuestas. El archivo
se guarda fuera del repositorio. Entre ''' cabe cualquier texto, también de varias líneas:

    observaciones = ['''Tres como máximo. Va antes que lo demás y se puede omitir.''']

    [[respuesta]]
    de = ["C-1", "C-2", "I-1"]    # Las que comparten prueba, juntas.
    cumple = "sí"                 # "sí", "no" o "sin comprobar"
    test_detecta = "sí"           # Igual. Solo si hay algún C-N: si el test que nombra la
                                  # especificación falla con el criterio roto, con sus valores.
    prueba = '''Con qué se ha comprobado o por qué no se ha podido.'''

    [[bloqueo]]                   # Uno, al menos, por cada "no".
    de = ["C-2"]                  # O lo que incumple: una regla (R-N), un límite, un test existente.
    donde = "ruta/archivo:12"
    reproducir = '''Pasos.'''
    esperado = '''Qué se esperaba.'''
    ocurre = '''Qué ocurre.'''

En la vía rápida no hay especificación: se responde solo por C-1, el test que reproduce el fallo, y
su respuesta lleva además «criterio», con el nombre del test y lo que espera.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import check_pr

YES, NO, PENDING = STATES = ("sí", "no", "sin comprobar")
CLEAN, BLOCKED, INCOMPLETE = VERDICTS = ("SIN BLOQUEOS", "CON BLOQUEOS", "INCOMPLETA")
MAX_OBSERVATIONS = 3
BLOCK_FIELDS = ("de", "donde", "reproducir", "esperado", "ocurre")


def is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(text, str) and text.strip() for text in value)


def form_problems(data: dict, fast: bool) -> list[str]:
    """Campos que faltan, sobran o no tienen el tipo esperado."""
    problems = [f"sobra «{key}»" for key in data
                if key not in ("observaciones", "respuesta", "bloqueo")]
    observations = data.get("observaciones", [])
    if not is_texts(observations) or len(observations) > MAX_OBSERVATIONS:
        problems.append(f"«observaciones» es una lista de {MAX_OBSERVATIONS} textos como máximo")
    for kind in ("respuesta", "bloqueo"):
        tables = data.get(kind, [])
        if not isinstance(tables, list) or not all(isinstance(table, dict) for table in tables):
            problems.append(f"cada {kind} empieza por [[{kind}]], con dos corchetes")
            continue
        for number, table in enumerate(tables, 1):
            fields = BLOCK_FIELDS
            if kind == "respuesta":
                fields = ("de", "cumple", "prueba", *(["criterio"] if fast else []),
                          *(["test_detecta"] if "C-" in str(table.get("de")) else []))
            name = f"{kind} {number}"
            problems += [f"{name}: sobra «{field}»" for field in table if field not in fields]
            for field in fields:
                value = table.get(field)
                if not value or not is_texts(value if field == "de" else [value]):
                    problems.append(f"{name}: «{field}» falta o no es "
                                    + ("una lista de textos" if field == "de" else "un texto"))
                elif field in ("cumple", "test_detecta") and value not in STATES:
                    problems.append(f"{name}: «{field}» es «{'», «'.join(STATES)}»")
                elif field == "donde" and not re.fullmatch(r"\S.*:[1-9]\d*", value):
                    problems.append(f"{name}: «donde» es archivo:línea")
    return problems


def ids_with(data: dict, state: str) -> set[str]:
    """Identificadores con ese estado, por sí mismos o por su test."""
    return {name for answer in data.get("respuesta", []) for name in answer["de"]
            if answer["cumple"] == state
            or name.startswith("C-") and answer["test_detecta"] == state}


def answer_problems(data: dict, expected: list[str]) -> list[str]:
    """Todo tiene una respuesta, y cada «no», su bloqueo."""
    answered = [name for answer in data.get("respuesta", []) for name in answer["de"]]
    blocked = {name for block in data.get("bloqueo", []) for name in block["de"]}
    failed = ids_with(data, NO)
    return ([f"falta la respuesta de {name}" for name in expected if name not in answered]
            + [f"sobra {name}: no está en la especificación"
               for name in dict.fromkeys(answered) if name not in expected]
            + [f"{name} tiene varias respuestas"
               for name in dict.fromkeys(answered) if answered.count(name) > 1]
            + [f"falta el bloqueo de {name}" for name in sorted(failed - blocked)]
            + [f"hay un bloqueo de {name}, pero ninguna respuesta suya es «no»"
               for name in sorted(blocked - failed) if re.fullmatch(r"[CI]-\d+", name)])


def verdict(data: dict) -> str:
    if data.get("bloqueo"):
        return BLOCKED
    return INCOMPLETE if ids_with(data, PENDING) else CLEAN


def heading(verdict: str, commit: str) -> str:
    """Primera línea del informe. verificado.py lo reconoce por ella."""
    return f"**/verificar: {verdict}** · commit {commit}"


def label(names: list[str]) -> str:
    """«C-1 a C-4, C-7», en lugar de nombrarlos uno a uno."""
    runs: list[list[tuple[str, int]]] = []
    for kind, number in sorted((name[0], int(name[2:])) for name in names):
        if runs and runs[-1][-1] == (kind, number - 1):
            runs[-1].append((kind, number))
        else:
            runs.append([(kind, number)])
    shown = [[f"{kind}-{number}" for kind, number in run] for run in runs]
    return ", ".join(f"{run[0]} a {run[-1]}" if len(run) > 2 else ", ".join(run) for run in shown)


def item(text: str, level: int = 0) -> str:
    """Elemento de una lista. Sus demás líneas se sangran para que sigan dentro."""
    indent = "  " * level
    return f"{indent}- " + text.strip().replace("\n", f"\n{indent}  ")


def report(data: dict, expected: list[str], commit: str) -> str:
    answers, observations = data["respuesta"], data.get("observaciones", [])
    blocks, criteria, pending = [], [], []
    for block in data.get("bloqueo", []):
        blocks += [item(f"`{block['donde']}` ({', '.join(block['de'])})"),
                   item(f"**Cómo reproducirlo:** {block['reproducir'].strip()}", 1),
                   item(f"**Se esperaba:** {block['esperado'].strip()}", 1),
                   item(f"**Ocurre:** {block['ocurre'].strip()}", 1)]
    for answer in answers:
        name = label(answer["de"]) + (f", {answer['criterio'].strip()}" if "criterio" in answer else "")
        state = ", no se cumple" if answer["cumple"] == NO else ""
        line = item(f"**{name}{state}:** {answer['prueba'].strip()}")
        (pending if answer["cumple"] == PENDING else criteria).append(line)
        if answer.get("test_detecta") == PENDING:
            tests = label([name for name in answer["de"] if name.startswith("C-")])
            pending.append(item(f"Si el test que nombra la especificación detecta la rotura: {tests}."))
    met = [name for answer in answers if answer["cumple"] == YES for name in answer["de"]]
    count = " y ".join(
        f"{sum(name.startswith(kind) for name in met)} de {total} {noun}"
        for kind, noun in (("C-", "criterios"), ("I-", "interpretaciones (I-N)"))
        if (total := sum(name.startswith(kind) for name in expected)))
    sections = [
        heading(verdict(data), commit),
        "" if blocks or observations or pending else "Sin hallazgos.",
        "\n".join(["**Bloquean:**", "", *blocks]) if blocks else "",
        "\n".join([f"**Criterios:** se cumplen {count}.", "", *criteria]),
        "\n".join(["**Observaciones:**", "", *map(item, observations)]) if observations else "",
        "\n".join(["**Sin comprobar:**", "", *pending]) if pending else "",
        "Este informe no vale para commits posteriores.",
    ]
    return "\n\n".join(section.strip() for section in sections if section) + "\n"


def refuse(problems: list[str]) -> None:
    if problems:
        sys.exit("\n  - ".join(["FALLA  No hay informe:", *problems]))


def gh(*arguments: str) -> str:
    # which encuentra también un gh.cmd, que Windows no ejecuta solo por su nombre.
    result = subprocess.run([shutil.which("gh") or "gh", *arguments],
                            stdout=subprocess.PIPE, encoding="utf-8")
    if result.returncode:
        sys.exit(f"FALLA  gh {' '.join(arguments[:2])}")
    return result.stdout


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pr", help="número de la PR")
    parser.add_argument("commit", help="SHA completo del commit verificado")
    parser.add_argument("respuestas", type=Path, help="archivo TOML")
    parser.add_argument("--mostrar", action="store_true", help="muestra el informe sin publicarlo")
    arguments = parser.parse_args()

    pull = json.loads(gh("pr", "view", arguments.pr, "--json", "body,headRefOid"))
    if pull["headRefOid"] != arguments.commit:
        refuse([f"el último commit de la PR es {pull['headRefOid']}, no el verificado: empieza de nuevo"])
    issue = check_pr.issue_number(pull["body"])
    expected = ["C-1"]
    if issue:
        path = f"specs/{issue}/spec.md"
        expected = check_pr.identifiers(check_pr.git("show", f"origin/main:{path}"))
    try:
        # PowerShell añade una marca al principio que TOML no admite.
        data = tomllib.loads(arguments.respuestas.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        refuse([f"no se puede leer {arguments.respuestas}: {error}"])
    refuse(form_problems(data, fast=not issue))
    refuse(answer_problems(data, expected))

    text = report(data, expected, arguments.commit)
    if arguments.mostrar:
        print(text, end="")
        return
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, "informe.md")
        file.write_text(text, encoding="utf-8", newline="\n")
        print(verdict(data), gh("pr", "comment", arguments.pr, "--body-file", str(file)).strip())


if __name__ == "__main__":
    main()
