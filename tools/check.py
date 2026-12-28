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
        run("Formato", ["gdformat", "--check", *SOURCES]),
        run("Lint", ["gdlint", *SOURCES]),
        run("Importación", [*engine, "--import"]),
        run("Tests", [*engine, "-s", "res://addons/gut/gut_cmdln.gd"], "All tests passed"),
    ]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
