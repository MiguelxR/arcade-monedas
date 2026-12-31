"""Rompe el código del juego, un cambio cada vez, y dice qué roturas no detecta ningún test.

Uso: python tools/mutar.py [--base origin/main] [--roturas <archivo>]

Prueba juntas dos clases de roturas:

- Automáticas: en las líneas de logic/ y scenes/*.gd que cambian respecto a --base, subidas o no.
  Con --base HEAD y todo subido no hay ninguna.
- Escritas: las del archivo de --roturas, que se guarda fuera del repositorio. Cada una empieza por
  «### » y un nombre, y lleva uno o varios cambios: la ruta, las líneas de antes y las de después.
  Las de antes son líneas completas, con su sangría, y aparecen una sola vez en el archivo:

    ### La especial vale lo mismo que una normal
    logic/score.gd
    <<<<<<<
    const SPECIAL_COIN_POINTS: int = 5
    =======
    const SPECIAL_COIN_POINTS: int = 1
    >>>>>>>

Es un informe: termina con código 0 aunque haya roturas sin detectar, porque algunas no cambian el
comportamiento. Trabaja en copias temporales; ni el repositorio ni el récord real se tocan.
"""

import argparse
import difflib
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import check

# Por rotura, en segundos. La suite tarda unos 6: esto solo corta un bucle infinito.
TIMEOUT = 30
# La mitad del equipo queda libre: si se satura, un test puede fallar sin que la rotura tenga que ver.
COPIES = max(1, min(8, (os.cpu_count() or 2) // 2))


@dataclass
class Break:
    name: str
    files: dict[str, str] = field(default_factory=dict)  # Ruta y contenido completo ya roto.
    problem: str = ""  # Por qué no se puede aplicar.


@dataclass
class Result:
    failed: list[str] = field(default_factory=list)
    problem: str = ""  # Por qué la suite no da un resultado válido.
    tests: int = 0


# --- GDScript y Godot: qué se rompe y cómo se pasan los tests ---

GAME_CODE = ["logic/*.gd", "scenes/*.gd"]
NOT_COMPILED = re.compile(r"Parse [Ee]rror|Compile Error|Failed to load script|Failed loading resource")
TEST_CASE = re.compile(r'<testcase name="([^"]*)".*? status="([^"]*)"')
NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")
COMPARISON = re.compile(r"(?<= )(?:==|!=|<=|>=|<|>)(?= )")
OPPOSITE = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "and": "or", "or": "and"}
CONDITION = re.compile(r"(?:^\s*(?:if|elif|while) (?P<block>.+):$)|(?: if (?P<inline>.+?) else )")
RETURN = re.compile(r"\breturn\b(?: (?P<value>.+))?$")
EMPTY = {"int": "0", "float": "0.0", "String": '""'}


def add_one(number: str) -> str:
    whole, dot, decimals = number.partition(".")
    return f"{int(whole) + 1}{dot}{decimals}"


def broken_return(value: str | None, kind: str) -> str:
    """Sin valor, la función sigue en lugar de salir. Con él, devuelve lo contrario o algo vacío."""
    if value is None:
        return "pass"
    if kind == "bool":
        return f"return not ({value})"
    if kind.startswith("Array"):
        return "return []"
    if re.match(r"(?:Vector|Rect)\d|Color$", kind):
        return f"return {kind}()"
    return f"return {EMPTY.get(kind, 'null')}"


def broken_lines(text: str, number: int) -> list[tuple[str, str]]:
    """Clase de rotura y línea ya rota. Una expresión partida en varias líneas no se rompe entera."""
    # Los textos y comentarios se tapan sin mover las columnas.
    hidden = check.TEXT_OR_COMMENT.sub(lambda match: re.sub(r"[^\n]", "_" if match[1] else " ", match[0]), text)
    line, code = text.split("\n")[number - 1], hidden.split("\n")[number - 1].rstrip()
    found = []

    def replace(kind: str, start: int, end: int, new: str) -> None:
        if line[start:end] != new:
            found.append((kind, line[:start] + new + line[end:]))

    for match in NUMBER.finditer(code):
        replace("número", *match.span(), add_one(match[0]))
    for match in COMPARISON.finditer(code):
        replace("comparación", *match.span(), OPPOSITE[match[0]])
    for match in re.finditer(r"\b(?:and|or)\b", code):
        replace("condición", *match.span(), OPPOSITE[match[0]])
    for match in CONDITION.finditer(code):
        start, end = match.span(match.lastgroup)
        replace("condición", start, end, f"not ({line[start:end]})")
    match = RETURN.search(code)
    if match and code.count("(") == code.count(")") and code.count("[") == code.count("]"):
        kinds = re.findall(r"-> ([\w\[\], ]+):", "\n".join(hidden.split("\n")[:number]))
        value = match["value"] and line[match.start("value"):match.end("value")]
        replace("return", *match.span(), broken_return(value, kinds[-1] if kinds else ""))
    return found


def godot(copy: Path, arguments: list[str], env: dict[str, str], timeout: int) -> tuple[int, str]:
    result = subprocess.run(
        [check.find_godot(), "--headless", "--path", ".", *arguments], cwd=copy, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        timeout=timeout)
    return result.returncode, result.stdout


def prepare_project(copy: Path) -> None:
    """Crea .godot/, sin el que Godot no conoce las clases del proyecto."""
    with check.temporary_user_data() as env:
        godot(copy, ["--import"], env, 300)


def run_tests(copy: Path) -> Result:
    """Solo los tests del juego."""
    with check.temporary_user_data() as env:
        report = Path(env["APPDATA"], "tests.xml")
        try:
            code, output = godot(copy, ["-s", "res://addons/gut/gut_cmdln.gd",
                                        f"-gjunit_xml_file={report.as_posix()}"], env, TIMEOUT)
        except subprocess.TimeoutExpired:
            return Result(problem=f"tiempo agotado ({TIMEOUT} s)")
        cases = TEST_CASE.findall(report.read_text(encoding="utf-8")) if report.exists() else []
    failed = [name for name, status in cases if status == "fail"]
    if NOT_COMPILED.search(output):
        # Los tests fallan en cadena, pero no por lo que comprueban.
        return Result(problem="no compila o no carga")
    if not cases:
        return Result(problem="la suite no ha llegado a terminar")
    if not failed and (code or check.ENGINE_ERRORS.search(output) or "All tests passed" not in output):
        return Result(problem="ningún test falla, pero check.py sí: hay un error de Godot o un test sin comprobaciones")
    return Result(failed, tests=len(cases))


# --- General ---


def git(*arguments: str) -> str:
    return subprocess.run(["git", "-c", "core.quotepath=off", *arguments], cwd=check.ROOT, check=True,
                          stdout=subprocess.PIPE, encoding="utf-8").stdout


def project_files() -> list[str]:
    """Los del repositorio tal como están en el disco, también los que aún no se han subido."""
    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")[:-1]
    return sorted(path for path in set(listed) if (check.ROOT / path).is_file())


def copy_project(paths: list[str], copy: Path) -> None:
    for path in paths:
        (copy / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(check.ROOT / path, copy / path)
        if path == "project.godot":
            # Una rotura que deja una variable sin usar debe llegar a los tests, no parar en un aviso.
            with (copy / path).open("a", encoding="utf-8") as settings:
                settings.write("\n[debug]\ngdscript/warnings/enable=false\n")


def read(path: str) -> str:
    return (check.ROOT / path).read_text(encoding="utf-8")


def changed_lines(base: str) -> dict[str, list[int]]:
    """Líneas nuevas o cambiadas desde el commit común con la base."""
    changed: dict[str, list[int]] = {}
    path = ""
    for line in git("diff", "--merge-base", "-U0", "--no-ext-diff", "--no-color", "--src-prefix=a/",
                    "--dst-prefix=b/", base, "--", *GAME_CODE).splitlines():
        if line.startswith("+++ "):
            path = line.removeprefix("+++ b/")
        elif match := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line):
            start, count = int(match[1]), int(match[2] or 1)
            changed.setdefault(path, []).extend(range(start, start + count))
    for path in git("ls-files", "-z", "--others", "--exclude-standard", "--", *GAME_CODE).split("\0")[:-1]:
        changed[path] = list(range(1, len(read(path).splitlines()) + 1))
    return changed


def automatic_breaks(base: str) -> list[Break]:
    breaks = []
    for path, numbers in changed_lines(base).items():
        text = read(path) if numbers else ""
        for number in numbers:
            for kind, broken in broken_lines(text, number):
                lines = text.split("\n")
                lines[number - 1] = broken
                breaks.append(Break(kind, {path: "\n".join(lines)}))
    return breaks


CHANGE = re.compile(r"^(\S+)\n<{7}\n(.*?)^={7}\n(.*?)^>{7}$\n?", re.DOTALL | re.MULTILINE)


def written_breaks(text: str, paths: list[str]) -> list[Break]:
    start, *sections = re.split(r"^### ", text, flags=re.MULTILINE)
    if start.strip() or not sections:
        return [Break("Archivo de roturas", problem="debe empezar por «### » y un nombre")]
    return [written_break(section, paths) for section in sections]


def written_break(section: str, paths: list[str]) -> Break:
    name, _, body = section.partition("\n")
    result = Break(name.strip())
    changes = CHANGE.findall(body)
    if not changes or CHANGE.sub("", body).strip():
        return Break(result.name, problem="no sigue el formato; consulta -h")
    for path, before, after in changes:
        if path not in paths:
            return Break(result.name, problem=f"no existe {path}")
        # El salto inicial obliga a que empiece al principio de una línea.
        text = "\n" + result.files.get(path, read(path))
        count = text.count("\n" + before)
        if not before or count != 1:
            return Break(result.name, problem=f"las líneas de antes aparecen {count} veces en {path}"
                         if before else "faltan las líneas de antes")
        result.files[path] = text.replace("\n" + before, "\n" + after)[1:]
    if all(read(path) == text for path, text in result.files.items()):
        return Break(result.name, problem="no cambia nada")
    return result


def try_break(copy: Path, broken: Break) -> Result:
    if broken.problem:
        return Result(problem=broken.problem)
    originals = {path: (copy / path).read_bytes() for path in broken.files}
    try:
        for path, text in broken.files.items():
            (copy / path).write_text(text, encoding="utf-8", newline="\n")
        return run_tests(copy)
    finally:
        for path, content in originals.items():
            (copy / path).write_bytes(content)


def run_breaks(breaks: list[Break], paths: list[str]) -> list[Result]:
    """Una copia del proyecto para cada rotura simultánea. Se para si la suite ya falla sin roturas."""
    with tempfile.TemporaryDirectory() as folder:
        first, *others = copies = [Path(folder, str(i)) for i in range(min(COPIES, len(breaks)))]
        copy_project(paths, first)
        prepare_project(first)
        for copy in others:
            shutil.copytree(first, copy)
        free: queue.Queue[Path] = queue.Queue()
        with ThreadPoolExecutor(len(copies)) as pool:
            # En todas a la vez, para que también se note si el equipo no da para tantas.
            clean = list(pool.map(run_tests, copies))
            for result in clean:
                if result.problem or result.failed:
                    raise SystemExit("FALLA  La suite no pasa sin roturas: "
                                     + (result.problem or ", ".join(result.failed)))
            print(f"OK     La suite pasa sin roturas: {clean[0].tests} tests", flush=True)
            for copy in copies:
                free.put(copy)

            def attempt(broken: Break) -> Result:
                copy = free.get()
                try:
                    result = try_break(copy, broken)
                finally:
                    free.put(copy)
                if not result.problem and result.tests != clean[0].tests:
                    return Result(problem=f"solo se ejecutan {result.tests} de {clean[0].tests} tests")
                return result

            return list(pool.map(attempt, breaks))


def describe(broken: Break) -> str:
    """Archivo, línea y cambio. Una rotura escrita puede tener varios."""
    shown = [f"  {broken.name}"]
    for path, text in broken.files.items():
        for line in list(difflib.unified_diff(read(path).splitlines(), text.splitlines(), n=0, lineterm=""))[2:]:
            match = re.match(r"@@ -(\d+)", line)
            shown.append(f"    {path}:{match[1]}" if match else f"      {line[0]} {line[1:]}".expandtabs(4).rstrip())
    return "\n".join(shown)


def show(breaks: list[Break], results: list[Result]) -> None:
    pairs = list(zip(breaks, results))
    groups = [
        ("NO DETECTADAS", [pair for pair in pairs if not pair[1].problem and not pair[1].failed]),
        ("SIN RESULTADO, no cuentan como detectadas", [pair for pair in pairs if pair[1].problem]),
        ("DETECTADAS", [pair for pair in pairs if pair[1].failed]),
    ]
    for title, group in groups:
        print(f"\n{title}: {len(group)}")
        for broken, result in group:
            print(describe(broken))
            if result.problem or result.failed:
                print(f"    → {result.problem or 'falla ' + ', '.join(result.failed)}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default="origin/main", help="commit o rama con que se compara")
    parser.add_argument("--roturas", type=Path, metavar="ARCHIVO", help="roturas escritas")
    arguments = parser.parse_args()
    if not check.find_godot():
        print("FALLA  No se encuentra Godot. Define la variable GODOT con la ruta del ejecutable.")
        return 1
    start = time.monotonic()
    paths = project_files()
    breaks = automatic_breaks(arguments.base)
    print(f"Roturas automáticas: {len(breaks)}", flush=True)
    if arguments.roturas:
        breaks = written_breaks(arguments.roturas.read_text(encoding="utf-8"), paths) + breaks
    if not breaks:
        print("No hay nada que romper")
        return 0
    show(breaks, run_breaks(breaks, paths))
    print(f"\n{len(breaks)} roturas en {time.monotonic() - start:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
