"""Calcula el veredicto de /verificar, escribe su informe y lo publica en la PR. El de /revisar lo hace
revision.py, que usa de aquí lo que comparten.

Uso: python tools/veredicto.py <número de PR> <commit verificado> <respuestas.toml> [--mostrar]

Quien verifica responde por cada criterio (C-N) y cada interpretación numerada (I-N) de la
especificación que hay en origin/main, y por cada criterio de mantenibilidad (M-N). El veredicto no
se escribe: sale de las respuestas. El archivo se guarda fuera del repositorio. Entre ''' cabe
cualquier texto, también de varias líneas:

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

    [[respuesta]]                 # Una por cada M-N, también en la vía rápida.
    de = ["M-1"]
    cumple = "sí"                 # "sí" o "no". "no aplica", solo si la PR no cambia ninguna línea
                                  # de código que se pueda citar: borra archivos, cambia imágenes...
    prueba = '''Qué se ha mirado, con un ruta/archivo:12, al menos, del código que cambia la PR. Si no
    hay nada de ese tipo, se cumple: cita dónde se ha mirado. Si no aplica, el motivo. De las que se
    cumplen, el informe solo enseña la primera línea citada.'''

    [[bloqueo]]                   # El de un M-N lleva otros campos.
    de = ["M-3"]
    donde = "ruta/archivo:12"     # Del código que cambia la PR.
    consecuencia = '''Qué cambio futuro y probable costará más, o qué fallo facilita.'''
    alternativa = '''Qué forma más sencilla hay.'''

Para los M-N, «código» es todo lo que se verifica: también un control, una skill o AGENTS.md, pero no
docs/, README.md ni una especificación.

Una PR sin issue no tiene especificación. Si su descripción tiene una sección «## Encargo», se responde
por cada criterio (C-N) de su tabla. Si la fila de uno acaba en «(sin test: <motivo>)», su «test_detecta»
admite además "no aplica", y el informe lo dice: lo decide el encargo, no quien verifica. No vale si la PR
cambia algo del producto, es decir, código que no está en tecnologia.PROTECTED. Sin esa sección, la vía
rápida, se responde por C-1, el test que reproduce el fallo, y su respuesta lleva además «criterio», con el
nombre del test y lo que espera.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path

import check_pr
import tecnologia

YES, NO, PENDING = STATES = ("sí", "no", "sin comprobar")
CLEAN, BLOCKED, INCOMPLETE = VERDICTS = ("SIN BLOQUEOS", "CON BLOQUEOS", "INCOMPLETA")
MAX_OBSERVATIONS = 3
BLOCK_FIELDS = ("de", "donde", "reproducir", "esperado", "ocurre")

# Lo que exige juicio: lo que se puede medir ya lo comprueba check.py. Nombre corto para el informe,
# cuándo se cumple y qué mirar. Lo propio de cada proyecto está en tecnologia.MAINTAINABILITY.
MAINTAINABILITY = {
    "M-1": ("nombres", "Los nombres dicen lo que hacen las cosas, y los comentarios son ciertos.",
            "Los nombres nuevos y los de lo que ahora hace otra cosa."),
    "M-2": ("sitio", "Cada cosa está donde le toca.",
            "Lo que se añade a un archivo que ya hacía otra cosa."),
    "M-3": ("abstracción", "La abstracción es la justa: ni trozos que solo se entienden juntos, ni "
            "capas que solo pasan la llamada, ni copias con otros nombres.",
            "Las funciones y clases nuevas, y las que ya había parecidas."),
    "M-4": ("nada de sobra", "No hay código para un futuro que nadie ha pedido ni valores sin explicar.",
            "Las constantes, los parámetros y las opciones nuevas, y con qué valores se usan."),
    "M-5": ("crecimiento", "Aguanta que haya más: ni el trabajo repetido ni lo que se guarda crecen "
            "sin límite.", "Los bucles, y lo que se crea y no se libera."),
}
NOT_APPLICABLE = "no aplica"
# Piden juicio, así que cada uno lleva su propia prueba: los de mantenibilidad y los de revision.py.
ALONE = ("M-", "E-")
MAINTAINABILITY_BLOCK_FIELDS = ("de", "donde", "consecuencia", "alternativa")
# Final de la fila de un criterio que no necesita test. El motivo puede llevar paréntesis.
WITHOUT_TEST = re.compile(r"\(sin test:\s*[^\s()](?:[^()]|\([^()]*\))*\)\s*\|?\s*$")
# Un criterio en una lista, una cita, un título o una fila, aunque le falte la primera barra.
LISTED_CRITERION = re.compile(r"\s*(?:[-+>#|]|\*\s|\d+[.)])[\s*_`\[\]x>#|+-]*C-?\d+\b|[\s*_`]*C-?\d+[\s*_`]*\|")
# «C-N: …», «**C-N.** …» o «C-N — …».
PARAGRAPH_CRITERION = re.compile(r"[\s*_`]*C-?\d+[*_`]*(?:[:.)]|\s+[-–—])")


def is_code(file: str) -> bool:
    """Lo que comprueba /verificar: todo, también los controles y las instrucciones, menos los documentos
    y las especificaciones, que son de /revisar."""
    return not (file.startswith("docs/") or file == "README.md" or check_pr.SPEC_FILE.fullmatch(file))


def criteria_help() -> str:
    lines = ["Criterios de mantenibilidad:", ""]
    for name, (short, met, look) in MAINTAINABILITY.items():
        own = tecnologia.MAINTAINABILITY.get(name, "")
        lines.append(f"  {name}, {short}: {met} Mira: {look} {own}".rstrip())
    return "\n".join(lines)


def is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(text, str) and text.strip() for text in value)


def is_maintainability(table: dict) -> bool:
    names = table.get("de")
    return is_texts(names) and any(name.startswith("M-") for name in names)


def fields_of(kind: str, table: dict,
              criterion_fields: dict[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    """Campos de una respuesta o de un bloqueo, con sus valores si no admiten cualquier texto."""
    if kind == "bloqueo":
        return dict.fromkeys(
            MAINTAINABILITY_BLOCK_FIELDS if is_maintainability(table) else BLOCK_FIELDS, ())
    if is_maintainability(table):
        return {"de": (), "cumple": (YES, NO, NOT_APPLICABLE), "prueba": ()}
    return {"de": (), "cumple": STATES, "prueba": (),
            **(criterion_fields if "C-" in str(table.get("de")) else {})}


def form_problems(data: dict, fields_of: Callable[[str, dict], dict[str, tuple[str, ...]]]) -> list[str]:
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
            problems += [f"{kind} {number}: {problem}"
                         for problem in table_problems(table, fields_of(kind, table))]
    return problems


def table_problems(table: dict, fields: dict[str, tuple[str, ...]]) -> list[str]:
    problems = [f"sobra «{field}»" for field in table if field not in fields]
    for field, allowed in fields.items():
        value = table.get(field)
        values = value if field == "de" else [value]
        if not value or not is_texts(values):
            problems.append(f"«{field}» falta o no es "
                            + ("una lista de textos" if field == "de" else "un texto"))
        elif allowed and not set(values) <= set(allowed):
            problems.append(f"«{field}» es «{'», «'.join(allowed)}»")
        elif field == "donde" and not re.fullmatch(r"\S.*:[1-9]\d*", value):
            problems.append("«donde» es archivo:línea")
        elif field == "de" and len(value) > 1:
            problems += [f"cada {kind}N va solo, sin otros en «de»" for kind in ALONE
                         if any(name.startswith(kind) for name in value)]
    return problems


def ids_with(data: dict, state: str) -> set[str]:
    """Identificadores con ese estado, por sí mismos o por su test."""
    return {name for answer in data.get("respuesta", []) for name in answer["de"]
            if answer.get("cumple") == state
            or name.startswith("C-") and answer["test_detecta"] == state}


def answer_problems(data: dict, expected: list[str]) -> list[str]:
    """Todo tiene una respuesta, y cada «no», su bloqueo."""
    answered = [name for answer in data.get("respuesta", []) for name in answer["de"]]
    blocked = {name for block in data.get("bloqueo", []) for name in block["de"]}
    failed = ids_with(data, NO)
    return ([f"falta la respuesta de {name}" for name in expected if name not in answered]
            + [f"sobra {name}: no es de lo que hay que responder"
               for name in dict.fromkeys(answered) if name not in expected]
            + [f"{name} tiene varias respuestas"
               for name in dict.fromkeys(answered) if answered.count(name) > 1]
            + [f"falta el bloqueo de {name}" for name in sorted(failed - blocked)]
            + [f"hay un bloqueo de {name}, pero ninguna respuesta suya es «no»"
               for name in sorted(blocked - failed) if re.fullmatch(r"[CEIM]-\d+", name)])


def text_lines(commit: str) -> dict[str, int]:
    """Cuántas líneas tiene cada archivo del commit. Sin vacíos ni binarios."""
    counts = re.findall(r"^\w+:([^\0]+)\0(\d+)$", check_pr.git("grep", "-I", "-c", "-z", "", commit),
                        re.MULTILINE)
    return {path: int(count) for path, count in counts}


def code_lines(files: list[str], commit: str) -> dict[str, int]:
    """Las del código de la lista. Un archivo borrado no está en el commit."""
    return {path: count for path, count in text_lines(commit).items() if path in files and is_code(path)}


def cited_lines(text: str, lines: dict[str, int]) -> list[str]:
    """Los archivo:línea del texto que existen en esos archivos."""
    return [match[0] for match in re.finditer(r"([\w./@+-]+):(\d+)", text)
            if 1 <= int(match[2]) <= lines.get(match[1], 0)]


def citation_problems(data: dict, lines: dict[str, int]) -> list[str]:
    """Una respuesta de mantenibilidad señala el código del que habla."""
    problems = [f"{answer['de'][0]}: «prueba» no cita ningún archivo:línea del código que cambia la PR"
                for answer in data.get("respuesta", []) if is_maintainability(answer)
                and answer["cumple"] != NOT_APPLICABLE and not cited_lines(answer["prueba"], lines)]
    problems += [f"{answer['de'][0]}: «{NOT_APPLICABLE}» no vale, porque la PR cambia código que se puede "
                 f"citar: responde «{YES}» o «{NO}» y cita en «prueba» un archivo:línea de ese código"
                 for answer in data.get("respuesta", []) if lines and answer["cumple"] == NOT_APPLICABLE]
    return problems + [f"bloqueo de {block['de'][0]}: «donde» no es una línea del código que cambia la PR"
                       for block in data.get("bloqueo", []) if is_maintainability(block)
                       and cited_lines(block["donde"], lines) != [block["donde"]]]


def verdict(data: dict) -> str:
    if data.get("bloqueo"):
        return BLOCKED
    return INCOMPLETE if ids_with(data, PENDING) else CLEAN


def heading(skill: str, verdict: str, commit: str) -> str:
    """Primera línea del informe. verificado.py lo reconoce por ella."""
    return f"**/{skill}: {verdict}** · commit {commit}"


def label(names: list[str]) -> str:
    """«C-1 a C-4, C-7», en lugar de nombrarlos uno a uno."""
    def number(name: str) -> int:
        return int(name[2:])

    runs: list[list[str]] = []
    for name in sorted(names, key=lambda name: (name[0], number(name))):
        if runs and name[0] == runs[-1][-1][0] and number(name) == number(runs[-1][-1]) + 1:
            runs[-1].append(name)
        else:
            runs.append([name])
    return ", ".join(f"{run[0]} a {run[-1]}" if len(run) > 2 else ", ".join(run) for run in runs)


def item(text: str, level: int = 0) -> str:
    """Elemento de una lista. Sus demás líneas se sangran para que sigan dentro."""
    indent = "  " * level
    return f"{indent}- " + text.strip().replace("\n", f"\n{indent}  ")


def titled(title: str, items: Iterable[str]) -> str:
    """Una lista con su título, o nada si está vacía."""
    shown = [*items]
    return "\n".join([f"**{title}:**", "", *shown]) if shown else ""


def assemble(first_line: str, blocks: list[str], answers: list[str], observations: list[str],
             pending: list[str]) -> str:
    """Lo que bloquea va primero, y las secciones vacías no salen."""
    sections = [
        first_line,
        "" if blocks or observations or pending else "Sin hallazgos.",
        titled("Bloquean", blocks),
        *answers,
        titled("Observaciones", map(item, observations)),
        titled("Sin comprobar", pending),
        "Este informe no vale para commits posteriores.",
    ]
    return "\n\n".join(section.strip() for section in sections if section) + "\n"


def maintainability_section(data: dict, lines: dict[str, int]) -> str:
    """Los que se cumplen, juntos en una línea, y los demás, cada uno en la suya."""
    met, others = [], []
    for answer in sorted(filter(is_maintainability, data["respuesta"]), key=lambda answer: answer["de"]):
        name = f"{answer['de'][0]} {MAINTAINABILITY[answer['de'][0]][0]}"
        if answer["cumple"] == YES:
            met.append(f"{name} (`{cited_lines(answer['prueba'], lines)[0]}`)")
        else:
            state = "no se cumple" if answer["cumple"] == NO else NOT_APPLICABLE
            others.append(item(f"**{name}, {state}:** {answer['prueba'].strip()}"))
    summary = f" se cumplen {', '.join(met)}." if met else ""
    return "\n".join([f"**Mantenibilidad:**{summary}", *(["", *others] if others else [])])


def report(data: dict, expected: list[str], commit: str, lines: dict[str, int]) -> str:
    answers = [answer for answer in data["respuesta"] if not is_maintainability(answer)]
    blocks, criteria, pending = [], [], []
    for block in data.get("bloqueo", []):
        blocks.append(item(f"`{block['donde']}` ({', '.join(block['de'])})"))
        if is_maintainability(block):
            blocks += [item(f"**Consecuencia:** {block['consecuencia'].strip()}", 1),
                       item(f"**Alternativa:** {block['alternativa'].strip()}", 1)]
            continue
        blocks += [item(f"**Cómo reproducirlo:** {block['reproducir'].strip()}", 1),
                   item(f"**Se esperaba:** {block['esperado'].strip()}", 1),
                   item(f"**Ocurre:** {block['ocurre'].strip()}", 1)]
    for answer in answers:
        name = label(answer["de"]) + (f", {answer['criterio'].strip()}" if "criterio" in answer else "")
        state = ", no se cumple" if answer["cumple"] == NO else ""
        state += ", sin test" if answer.get("test_detecta") == NOT_APPLICABLE else ""
        line = item(f"**{name}{state}:** {answer['prueba'].strip()}")
        (pending if answer["cumple"] == PENDING else criteria).append(line)
        if answer.get("test_detecta") == PENDING:
            tests = label([name for name in answer["de"] if name.startswith("C-")])
            pending.append(item(f"Si su test detecta la rotura: {tests}."))
    met = [name for answer in answers if answer["cumple"] == YES for name in answer["de"]]
    count = " y ".join(
        f"{sum(name.startswith(kind) for name in met)} de {total} {noun}"
        for kind, noun in (("C-", "criterios"), ("I-", "interpretaciones (I-N)"))
        if (total := sum(name.startswith(kind) for name in expected)))
    return assemble(heading("verificar", verdict(data), commit), blocks, [
        "\n".join([f"**Criterios:** se cumplen {count}.", "", *criteria]),
        maintainability_section(data, lines),
    ], data.get("observaciones", []), pending)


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


def start(description: str) -> tuple[argparse.Namespace, dict, dict]:
    """Los argumentos, la PR y las respuestas. Solo sirve el último commit de la PR."""
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("pr", help="número de la PR")
    parser.add_argument("commit", help="SHA completo del commit comprobado")
    parser.add_argument("respuestas", type=Path, help="archivo TOML")
    parser.add_argument("--mostrar", action="store_true", help="muestra el informe sin publicarlo")
    arguments = parser.parse_args()

    pull = json.loads(gh("pr", "view", arguments.pr, "--json", "body,headRefOid,files"))
    if pull["headRefOid"] != arguments.commit:
        refuse([f"el último commit de la PR es {pull['headRefOid']}, no el comprobado: empieza de nuevo"])
    try:
        # PowerShell añade una marca al principio que TOML no admite.
        return arguments, pull, tomllib.loads(arguments.respuestas.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        refuse([f"no se puede leer {arguments.respuestas}: {error}"])


def publish(arguments: argparse.Namespace, verdict: str, text: str) -> None:
    if arguments.mostrar:
        print(text, end="")
        return
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, "informe.md")
        file.write_text(text, encoding="utf-8", newline="\n")
        print(verdict, gh("pr", "comment", arguments.pr, "--body-file", str(file)).strip())


def assignment(body: str) -> str | None:
    """Lo que hay en «## Encargo», o None si no está. Si se repite, todo junto."""
    sections = re.findall(r"^## Encargo\s*?$(.*?)(?=^## |\Z)", body, re.MULTILINE | re.DOTALL)
    return "\n".join(sections) if sections else None


def unseen_criteria(section: str) -> list[str]:
    """Líneas que son un criterio para quien las lee, pero no para identifiers."""
    lines = section.splitlines()
    # Las dos primeras filas son la cabecera.
    unseen = [line for line in lines if line.lstrip().startswith("|")][2:]
    for before, line in zip(["", *lines], lines):
        # Dentro de un párrafo, una línea puede empezar nombrando un criterio a mitad de frase.
        starts = not before.strip() or before.startswith("|")
        if LISTED_CRITERION.match(line) or starts and PARAGRAPH_CRITERION.match(line):
            unseen.append(line)
    return [line for line in dict.fromkeys(unseen) if not check_pr.identifiers(line)]


def assignment_problems(section: str) -> list[str]:
    """Un criterio que no se reconoce no lo comprobaría nadie."""
    problems = [] if check_pr.identifiers(section) else ["no hay criterios, «| C-N | … |»"]
    problems += [f"esta línea no es un criterio, «| C-N | … |»: {line.strip()}"
                 for line in unseen_criteria(section)]
    return [f"«## Encargo»: {problem}" for problem in problems + check_pr.repeated(section)]


def product_files(commit: str) -> list[str]:
    """Lo que cambia la PR y no es un control, una instrucción ni un documento."""
    # Con git, y no con la lista de gh, se ven todos y también la ruta antigua de los que se mueven.
    diff = check_pr.git("diff", "--name-only", "--no-renames", "-z", f"origin/main...{commit}")
    return [file for file in diff.split("\0")[:-1]
            if is_code(file) and not file.startswith(tecnologia.PROTECTED)]


def untested_problems(data: dict, section: str, commit: str) -> list[str]:
    """Que un criterio no necesite test lo decide el encargo, y nunca para el producto."""
    untested = sorted(name for name in ids_with(data, NOT_APPLICABLE) if name.startswith("C-"))
    if untested and (product := product_files(commit)):
        return [f"{label(untested)}: «{NOT_APPLICABLE}» no vale en «test_detecta», porque la PR cambia el "
                f"producto ({product[0]}) y eso necesita un test"]
    marked = {name for row in section.splitlines() if WITHOUT_TEST.search(row)
              for name in check_pr.identifiers(row)}
    return [f"{name}: «{NOT_APPLICABLE}» no vale en «test_detecta», porque su fila de «## Encargo» no acaba "
            "en «(sin test: <motivo>)»" for name in untested if name not in marked]


def main() -> None:
    arguments, pull, data = start(f"{__doc__}\n{criteria_help()}")
    expected, criterion_fields = ["C-1"], {"test_detecta": STATES}
    section = assignment(pull["body"])
    if issue := check_pr.issue_number(pull["body"]):
        path = f"specs/{issue}/spec.md"
        expected = check_pr.identifiers(check_pr.git("show", f"origin/main:{path}"))
    elif section is not None:
        refuse(assignment_problems(section))
        expected = check_pr.identifiers(section)
        criterion_fields = {"test_detecta": (*STATES, NOT_APPLICABLE)}
    else:
        criterion_fields["criterio"] = ()
    refuse(form_problems(data, partial(fields_of, criterion_fields=criterion_fields)))
    refuse(answer_problems(data, [*expected, *MAINTAINABILITY]))
    refuse(untested_problems(data, section or "", arguments.commit))
    # gh da 100 archivos como máximo: en una PR mayor hay que citar alguno de ellos.
    lines = code_lines([file["path"] for file in pull["files"]], arguments.commit)
    refuse(citation_problems(data, lines))
    publish(arguments, verdict(data), report(data, expected, arguments.commit, lines))


if __name__ == "__main__":
    main()
