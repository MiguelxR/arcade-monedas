"""Abre el juego para jugar una regla con distintos valores antes de decidirla.

Uso: python tools/probar.py <archivo>

Primero abre el juego como está y después, de una en una, cada alternativa del archivo. Al cerrar una
ventana se abre la siguiente; el título dice cuál es. El archivo se guarda fuera del repositorio y
tiene el formato de las roturas de mutar.py: «### » y un nombre, y uno o varios cambios con la ruta,
las líneas completas de antes, que aparecen una sola vez, y las de después:

    ### El jugador va más rápido
    logic/player_motion.gd
    <<<<<<<
    const SPEED: float = 80.0
    =======
    const SPEED: float = 100.0
    >>>>>>>

Antes de abrir nada comprueba que todas compilan y arrancan. No limita lo que dura una partida.
Trabaja en copias temporales, con su propio récord, que borra al terminar o con Ctrl+C.
"""

import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import check
import mutar


def run_game(name: str, copy: Path, arguments: list[str], timeout: int | None) -> bool:
    with check.temporary_user_data() as env:
        return check.run(name, [check.find_godot(), "--path", str(copy), *arguments],
                         env=env, timeout=timeout)


def prepare(copy: Path, paths: list[str], version: mutar.Break, title: str) -> bool:
    """Crea la copia con sus cambios y comprueba, sin ventana, que compila y arranca."""
    mutar.copy_project(paths, copy)
    for path, text in version.files.items():
        (copy / path).write_text(text, encoding="utf-8", newline="\n")
    # Godot lo lee después de project.godot. El nombre del proyecto es el título de la ventana.
    (copy / "override.cfg").write_text(
        f"[application]\nconfig/name={json.dumps(title, ensure_ascii=False)}\n", encoding="utf-8")
    return (run_game(f"Importación de «{title}»", copy, ["--headless", "--import"], 300)
            and run_game(f"Arranque de «{title}»", copy, ["--headless", "--quit-after", "10"], 60))


def play(versions: list[mutar.Break], paths: list[str], headless: bool = False) -> bool:
    """headless no abre ventana: solo sirve para los tests en un equipo sin pantalla."""
    with tempfile.TemporaryDirectory() as folder:
        games = [(f"{i} de {len(versions)}: {version.name}", Path(folder, str(i)), version)
                 for i, version in enumerate(versions, 1)]
        # Pocas a la vez: preparar cada una tarda unos segundos y el mantenedor está esperando.
        with ThreadPoolExecutor(3) as pool:
            ready = list(pool.map(lambda game: prepare(game[1], paths, game[2], game[0]), games))
        if not all(ready):
            print("No se abre ninguna: corrige antes la que falla")
            return False
        for title, copy, _ in games:
            print(f"\nJugando {title}. Cierra la ventana para seguir", flush=True)
            if not run_game("Partida", copy, ["--headless"] if headless else [], None):
                return False
    return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("archivo", type=Path, help="alternativas escritas")
    arguments = parser.parse_args()
    if not check.find_godot():
        print("FALLA  No se encuentra Godot. Define la variable GODOT con la ruta del ejecutable.")
        return 1
    paths = mutar.project_files()
    alternatives = mutar.written_breaks(arguments.archivo.read_text(encoding="utf-8"), paths)
    problems = [f"{version.name}: {version.problem}" for version in alternatives if version.problem]
    if problems:
        check.report("Alternativas", problems)
        return 1
    return 0 if play([mutar.Break("Como está ahora"), *alternatives], paths) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("\nInterrumpido: copias borradas")
