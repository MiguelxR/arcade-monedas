"""Valida el proyecto. Es el mismo comando en tu PC, para el agente y en el CI.

Uso: python tools/check.py
Godot se busca en la variable GODOT y después como "godot" en el PATH.
"""

import os
import re
import shutil
import subprocess
import sys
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
    """Los tests no usan la ruta real de user://: cada ejecución necesita la suya."""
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


def read_scripts(folder: str) -> dict[str, str]:
    return {path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
            for path in sorted((ROOT / folder).rglob("*.gd"))}


def staged(path: str) -> str:
    """Contenido que se subiría. El editor puede cambiar la copia de trabajo sin consecuencias."""
    return subprocess.run(["git", "show", f":{path}"], cwd=ROOT, check=True,
                          stdout=subprocess.PIPE, encoding="utf-8").stdout


def report(name: str, problems: list[str]) -> bool:
    print(f"{'FALLA ' if problems else 'OK    '} {name}", flush=True)
    for problem in problems:
        print(f"  - {problem}")
    return not problems


def run(name: str, command: list[str], must_contain: str = "") -> bool:
    """Ejecuta un paso y muestra su salida solo si falla."""
    try:
        result = subprocess.run(
            command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=300,
        )
    except FileNotFoundError:
        print(f"FALLA  {name}: no se encuentra {command[0]}")
        return False
    except subprocess.TimeoutExpired:
        print(f"FALLA  {name}: tiempo agotado (300 s)")
        return False
    output = result.stdout
    passed = (
        result.returncode == 0
        and not ENGINE_ERRORS.search(output)
        and must_contain in output
    )
    print(f"{'OK    ' if passed else 'FALLA '} {name}", flush=True)
    if not passed:
        print(output)
    return passed


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    godot = os.environ.get("GODOT") or shutil.which("godot")
    if not godot:
        print("No se encuentra Godot. Define la variable GODOT con la ruta del ejecutable.")
        return 1
    engine = [godot, "--headless", "--path", "."]
    results = [
        run("Tests de los controles", [sys.executable, "-m", "unittest", "discover", "-s", "tools"]),
        report("logic/ sin nodos, entrada ni archivos", logic_problems(read_scripts("logic"))),
        report("Tests sin la ruta real de user://", user_path_problems(read_scripts("tests"))),
        report("project.godot sin cabecera del editor", project_problems(staged("project.godot"))),
        run("Formato", ["gdformat", "--check", *SOURCES]),
        run("Lint", ["gdlint", *SOURCES]),
        run("Importación", [*engine, "--import"]),
        run("Tests", [*engine, "-s", "res://addons/gut/gut_cmdln.gd"], "All tests passed"),
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
