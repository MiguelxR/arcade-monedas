"""Valida el proyecto. Es el mismo comando en tu PC, para el agente y en el CI.

Uso: python tools/check.py
Godot se busca en la variable GODOT y después como "godot" en el PATH.
"""

import contextlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ["logic", "scenes", "tests"]
# Godot y GUT pueden terminar con código 0 aunque un script no compile.
ENGINE_ERRORS = re.compile(r"SCRIPT ERROR|Parse Error|Failed to load script|Failed loading resource")
# Lo único con mayúscula inicial que usa logic/, además de sus propias clases: tipos sin nodos,
# entrada ni archivos. Una lista de lo prohibido dejaría pasar las clases que olvidara.
PURE_TYPES = set(
    "Variant Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i Rect2 Rect2i Transform2D Color "
    "String StringName Array Dictionary Callable Signal PackedByteArray PackedInt32Array "
    "PackedInt64Array PackedFloat32Array PackedFloat64Array PackedStringArray PackedVector2Array "
    "PackedColorArray Object RefCounted RandomNumberGenerator".split()
)
# Comentarios y textos de GDScript. El grupo captura solo los textos.
TEXT_OR_COMMENT = re.compile(
    r'''#[^\n]*|(""".*?"""|\'{3}.*?\'{3}|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')''', re.DOTALL
)


def logic_problems(sources: dict[str, str]) -> list[str]:
    """logic/ no usa nodos, entrada ni archivos."""
    code = {path: TEXT_OR_COMMENT.sub('""', text) for path, text in sources.items()}
    own = set(re.findall(r"\b(?:class_name|class|enum)\s+(\w+)", "\n".join(code.values())))
    problems = []
    for path, text in code.items():
        # OS e IP son clases del motor; el resto de nombres en mayúsculas son constantes.
        names = set(re.findall(r"\b(?:[A-Z]\w*[a-z]\w*|OS|IP)\b", text)) - PURE_TYPES - own
        # Cargar un recurso o heredar de una ruta traería cualquier clase sin nombrarla.
        names |= set(re.findall(r'\b(?:pre)?load\b(?=\s*\()|\bextends\s+""', text))
        problems += [f"{path} usa {name}" for name in sorted(names)]
    return problems


def user_path_problems(sources: dict[str, str]) -> list[str]:
    """Los tests no nombran la ruta real de user://: quien ejecuta GUT sin check.py la usaría."""
    problems = []
    for path, text in sources.items():
        texts = [match[1] or "" for match in TEXT_OR_COMMENT.finditer(text)]
        problems += [f"{path}: {found} es una ruta fija; añade %d con OS.get_process_id()"
                     for found in texts if "user://" in found and "%" not in found]
        problems += [f"{path} usa {name}" for name in re.findall(
            r"\b(?:DEFAULT_PATH|get_user_data_dir)\b", TEXT_OR_COMMENT.sub('""', text))]
    return problems


def project_problems(project: str) -> list[str]:
    """La cabecera que añade el editor de Godot no se sube."""
    return ["project.godot tiene la cabecera del editor"] if project.startswith(";") else []


def uid_problems(files: set[str]) -> list[str]:
    """Godot identifica cada script por su .uid: si falta, cada equipo genera uno distinto."""
    missing = [f"falta {file}.uid: lo crea Godot en el paso «Importación»; añádelo con git add"
               for file in files if file.endswith(".gd") and f"{file}.uid" not in files]
    loose = [f"{file} no tiene script: muévelo con él o bórralo, y repite git add"
             for file in files if file.endswith(".uid") and file.removesuffix(".uid") not in files]
    return sorted(missing + loose)


def read_scripts(folder: str) -> dict[str, str]:
    return {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted((ROOT / folder).rglob("*.gd"))}


def staged(*arguments: str) -> str:
    """Lee con git lo que se subiría. La copia de trabajo puede ser distinta."""
    return subprocess.run(["git", *arguments], cwd=ROOT, check=True,
                          stdout=subprocess.PIPE, encoding="utf-8").stdout


def report(name: str, problems: list[str]) -> bool:
    print(f"{'FALLA ' if problems else 'OK    '} {name}", flush=True)
    for problem in problems:
        print(f"  - {problem}")
    return not problems


def run(name: str, command: list[str], must_contain: str = "",
        env: dict[str, str] | None = None, timeout: int = 300) -> bool:
    """Ejecuta un paso y muestra su salida solo si falla."""
    try:
        result = subprocess.run(
            command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env,
        )
    except FileNotFoundError:
        print(f"FALLA  {name}: no se encuentra {command[0]}")
        return False
    except subprocess.TimeoutExpired as error:
        # Lo último que ha escrito dice dónde se ha parado. En Linux llega sin decodificar.
        output = error.output or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", "replace")
        print(f"FALLA  {name}: tiempo agotado ({timeout} s)\n{output}", flush=True)
        return False
    output = result.stdout
    passed = (
        result.returncode == 0
        and not ENGINE_ERRORS.search(output)
        and must_contain in output
    )
    # De una vez: puede haber varios pasos a la vez.
    print(f"OK     {name}" if passed else f"FALLA  {name}\n{output}", flush=True)
    return passed


def run_together(steps: dict[str, list[str]]) -> bool:
    """Pasos independientes. La mitad del equipo queda libre: mutar.py y Godot abren otros."""
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        return all(list(pool.map(run, steps.keys(), steps.values())))


def run_tool_tests() -> bool:
    """Un proceso por archivo."""
    files = sorted(path.name for path in (ROOT / "tools").glob("test_*.py"))
    return run_together({f"Tests de los controles: {file}": [
        sys.executable, "-m", "unittest", "discover", "-s", "tools", "-p", file] for file in files})


def find_godot() -> str | None:
    return os.environ.get("GODOT") or shutil.which("godot")


@contextlib.contextmanager
def temporary_user_data():
    """Entorno con un user:// temporal: el real guarda el récord de quien juega en este PC."""
    with tempfile.TemporaryDirectory() as data:
        # Godot busca user:// en APPDATA (Windows) o en XDG_DATA_HOME (Linux).
        yield os.environ | {"APPDATA": data, "XDG_DATA_HOME": data}


def run_godot(name: str, arguments: list[str], must_contain: str = "",
              headless: bool = True, timeout: int = 300) -> bool:
    with temporary_user_data() as env:
        options = ["--headless"] if headless else []
        return run(name, [find_godot(), *options, "--path", ".", *arguments],
                   must_contain, env, timeout)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not find_godot():
        print("No se encuentra Godot. Define la variable GODOT con la ruta del ejecutable.")
        return 1
    results = [
        run_tool_tests(),
        report("logic/ sin nodos, entrada ni archivos", logic_problems(read_scripts("logic"))),
        report("Tests sin la ruta real de user://", user_path_problems(read_scripts("tests"))),
        report("project.godot sin cabecera del editor",
               project_problems(staged("show", ":project.godot"))),
        report("Cada script con su .uid", uid_problems(
            set(staged("ls-files", "-z", "--", *SOURCES).split("\0")[:-1]))),
        run_together({
            "Formato": ["gdformat", "--check", *SOURCES],
            "Lint": ["gdlint", *SOURCES],
            "Calidad": [sys.executable, "tools/calidad.py"],
        }),
        run_godot("Importación", ["--import"]),
        run_godot("Tests", ["-s", "res://addons/gut/gut_cmdln.gd"], "All tests passed"),
        # Al final y sola, para que nada le quite tiempo.
        run("Rendimiento", [sys.executable, "tools/rendimiento.py"]),
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
