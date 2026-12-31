"""Abre una escena, la dibuja y guarda un PNG fuera del repositorio.

Uso: python tools/capturar.py <escena> <imagen.png> [--preparar <código>]

--preparar recibe GDScript que se ejecuta antes de capturar, sin exigir tipos. Dispone de «escena»,
el nodo raíz ya abierto, y puede usar await. Ejemplos con scenes/main.tscn:

  Moneda rosa:
    --preparar 'for i in 5: escena._on_coin_collected(escena._coins[0])'
  Fin:
    --preparar 'escena._physics_process(60.0)'
  Pausa:
    --preparar 'var p = InputEventKey.new(); p.keycode = KEY_P; p.pressed = true; root.push_input(p)'

Necesita pantalla: abre una ventana un instante. El récord real no se toca.
"""

import argparse
import shutil
import sys
import tempfile
import textwrap
from pathlib import Path

import calidad
import check

TIMEOUT = 60
# Va tras la primera línea de un script: sin él, project.godot exige tipos también fuera del repositorio.
UNTYPED = f"@warning_ignore_start({str(sorted(calidad.WARNINGS))[1:-1]})\n"
SCRIPT = "extends SceneTree\n" + UNTYPED + """

func _initialize() -> void:
	var arguments := OS.get_cmdline_user_args()
	var packed := load(arguments[0]) as PackedScene
	if packed == null:
		return _fail("no se puede cargar la escena " + arguments[0])
	var scene := packed.instantiate()
	root.add_child(scene)
	# Hasta el primer fotograma no se ejecuta _ready.
	await process_frame
	await _prepare(scene)
	# Uno aplica lo que la preparación haya dejado aplazado y el otro espera a que se dibuje.
	await process_frame
	await process_frame
	var image := root.get_texture().get_image()
	if image == null or image.is_empty():
		return _fail("Godot no ha dibujado nada")
	image.convert(Image.FORMAT_RGB8)
	var pixels := image.get_data()
	# Desplazada un píxel (3 bytes) es idéntica: solo tiene un color.
	if pixels.slice(3) == pixels.slice(0, -3):
		return _fail("la imagen sale vacía: tiene un solo color")
	# Al tamaño de la ventana, como la ve quien juega.
	image.resize(root.size.x, root.size.y, Image.INTERPOLATE_NEAREST)
	if image.save_png(arguments[1]) != OK:
		return _fail("no se puede guardar la imagen")
	print("Captura terminada")
	quit()

func _fail(reason: String) -> void:
	print("Sin captura: ", reason)
	quit(1)

func _prepare(escena: Node) -> void:
	pass
"""


def output_problem(output: Path) -> str:
    """Las capturas no se suben: tampoco valen otros worktrees, que tienen su propio .git."""
    if output.suffix.lower() != ".png":
        return "la imagen debe terminar en .png"
    if not output.parent.is_dir():
        return f"no existe la carpeta {output.parent}"
    if any((folder / ".git").exists() for folder in output.parents):
        return f"{output} está dentro de un repositorio: guárdala fuera"
    return ""


def capture(scene: str, output: Path, prepare: str = "", headless: bool = False) -> bool:
    """headless no dibuja: solo sirve para probar los errores en un equipo sin pantalla."""
    # Prepara .godot/, que falta en un worktree nuevo.
    if not check.run_godot("Importación", ["--import"]):
        return False
    with tempfile.TemporaryDirectory() as folder:
        script, image = Path(folder, "captura.gd"), Path(folder, "captura.png")
        script.write_text(SCRIPT + textwrap.indent(prepare, "\t") + "\n", encoding="utf-8")
        if not check.run_godot("Captura", ["-s", str(script), "--", scene, image.as_posix()],
                               "Captura terminada", headless, TIMEOUT):
            return False
        shutil.copyfile(image, output)
    return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("escena", help="ruta desde la raíz, como scenes/main.tscn")
    parser.add_argument("imagen", type=Path, help="PNG de destino, fuera del repositorio")
    parser.add_argument("--preparar", default="", metavar="CÓDIGO", help="GDScript previo")
    arguments = parser.parse_args()
    output = arguments.imagen.resolve()
    problem = output_problem(output)
    if not problem and not check.find_godot():
        problem = "no se encuentra Godot; define la variable GODOT con la ruta del ejecutable"
    if problem:
        print(f"FALLA  {problem}")
        return 1
    if not capture(arguments.escena, output, arguments.preparar):
        return 1
    print(f"Guardada en {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
