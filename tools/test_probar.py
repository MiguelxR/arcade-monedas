"""Tests de tools/probar.py. Los ejecuta tools/check.py."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check
import mutar
import probar

# Apunta cada partida fuera de la copia y se cierra solo, después de los 10 fotogramas del arranque.
GAME = """extends Node
const SPEED: int = 1
func _ready() -> void:
	FileAccess.open("user://high_score.txt", FileAccess.WRITE).store_string("9")
func _process(_delta: float) -> void:
	if Engine.get_process_frames() < 20:
		return
	var played := FileAccess.open("PLAYED", FileAccess.READ_WRITE)
	played.seek_end()
	played.store_line("%s, velocidad %d, ventana %s" % [
		ProjectSettings.get_setting("application/config/name"), SPEED,
		DisplayServer.get_name() != "headless"])
	played.close()
	get_tree().quit()
"""
SCENE = """[gd_scene format=3]
[ext_resource type="Script" path="res://main.gd" id="1"]
[node name="Main" type="Node"]
script = ExtResource("1")
"""


class PlayTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.project, self.real, self.temporary = [base / name for name in ["project", "real", "temporary"]]
        for path in [self.project, self.real, self.temporary]:
            path.mkdir()
        self.played = base / "played.txt"
        self.played.touch()
        self.files = {
            "project.godot": 'config_version=5\n[application]\nconfig/name="Juego"\n'
                             'run/main_scene="res://main.tscn"\n'
                             # Una alternativa puede dejar avisos: no impiden jugarla.
                             '[debug]\ngdscript/warnings/inferred_declaration=2\n',
            "main.gd": GAME.replace("PLAYED", self.played.as_posix()), "main.tscn": SCENE}
        for path, text in self.files.items():
            (self.project / path).write_text(text, encoding="utf-8", newline="\n")
        for patch in [mock.patch.object(check, "ROOT", self.project),
                      mock.patch.object(tempfile, "tempdir", str(self.temporary)),
                      mock.patch.dict(os.environ, {"APPDATA": str(self.real), "XDG_DATA_HOME": str(self.real)})]:
            patch.start()
            self.addCleanup(patch.stop)

    def tearDown(self):
        """Pase lo que pase, no toca el proyecto ni el récord real y borra sus copias."""
        self.assertEqual({path.name: path.read_text(encoding="utf-8") for path in self.project.iterdir()},
                         self.files)
        self.assertEqual(list(self.real.iterdir()), [])
        self.assertEqual(list(self.temporary.iterdir()), [])

    def change(self, name: str, before: str, after: str) -> mutar.Break:
        self.assertIn(before, self.files["main.gd"])
        return mutar.Break(name, {"main.gd": self.files["main.gd"].replace(before, after)})

    def play(self, *versions: mutar.Break) -> tuple[bool, str]:
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            # El CI no tiene pantalla: la ventana solo se prueba en Windows.
            finished = probar.play([mutar.Break("Actual"), *versions], list(self.files), headless=os.name != "nt")
        return finished, shown.getvalue()

    def test_opens_each_version_in_order_and_says_which(self):
        finished, shown = self.play(self.change('Más "rápido"', "SPEED: int = 1", "SPEED: int = 2"))
        self.assertTrue(finished, shown)
        window = str(os.name == "nt").lower()
        self.assertEqual(self.played.read_text(encoding="utf-8").splitlines(), [
            f"1 de 2: Actual, velocidad 1, ventana {window}",
            f'2 de 2: Más "rápido", velocidad 2, ventana {window}'])
        self.assertIn('Jugando 2 de 2: Más "rápido"', shown)

    def test_opens_nothing_if_a_version_does_not_compile_or_start(self):
        finished, shown = self.play(
            self.change("no compila", "SPEED: int = 1", "SPEED: int = nada"),
            self.change("falla al arrancar", "() -> void:\n\tFile", "() -> void:\n\tget_node(\"x\").free()\n\tFile"))
        self.assertFalse(finished)
        self.assertIn("Parse Error", shown)
        self.assertIn("OK     Importación de «3 de 3: falla al arrancar»", shown)
        self.assertIn("FALLA  Arranque de «3 de 3: falla al arrancar»", shown)
        self.assertIn("No se abre ninguna", shown)
        self.assertEqual(self.played.read_text(encoding="utf-8"), "")

    def test_a_game_has_no_time_limit_and_can_be_interrupted(self):
        def run(name: str, *_, timeout: int | None, **__) -> bool:
            if name == "Partida":
                self.assertIsNone(timeout)
                raise KeyboardInterrupt
            return True

        with mock.patch.object(check, "run", side_effect=run), self.assertRaises(KeyboardInterrupt):
            self.play()

    def test_opens_nothing_if_a_change_cannot_be_applied(self):
        changes = self.played.with_name("cambios.txt")
        changes.write_text("### Otra\nmain.gd\n<<<<<<<\nno está\n=======\nx\n>>>>>>>\n", encoding="utf-8")
        with (mock.patch("sys.argv", ["probar.py", str(changes)]),
              mock.patch("sys.stdout", io.TextIOWrapper(io.BytesIO())) as shown,
              mock.patch.object(mutar, "project_files", return_value=list(self.files)),
              mock.patch.object(probar, "play") as play):
            self.assertEqual(probar.main(), 1)
            shown.seek(0)
            self.assertIn("Otra: las líneas de antes aparecen 0 veces en main.gd", shown.read())
        play.assert_not_called()


if __name__ == "__main__":
    unittest.main()
