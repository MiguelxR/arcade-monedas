"""Tests de tools/capturar.py que no abren ventana. Los ejecuta tools/check.py."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import calidad
import capturar
import check


class CaptureCase(unittest.TestCase):
    """Con Godot de verdad y un proyecto temporal. Sin pantalla solo se prueban los errores."""

    PROJECT = "config_version=5\n[debug]\n" + "".join(
        f"gdscript/warnings/{name}=2\n" for name in calidad.WARNINGS) + """[rendering]
renderer/rendering_method="gl_compatibility"
"""
    SCRIPT = "extends Node2D\n@onready var _box: ColorRect = $Box\nfunc _ready() -> void:\n\t_box.show()\n"
    SCENE = """[gd_scene format=3]
[ext_resource type="Script" path="res://main.gd" id="1"]
[node name="Main" type="Node2D"]
script = ExtResource("1")
[node name="Box" type="ColorRect" parent="."]
offset_right = 50.0
offset_bottom = 50.0
"""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.output = base / "a.png"
        self.project = base / "project"
        self.project.mkdir()
        (self.project / "project.godot").write_text(self.PROJECT, encoding="utf-8")
        (self.project / "main.gd").write_text(self.SCRIPT, encoding="utf-8")
        (self.project / "main.tscn").write_text(self.SCENE, encoding="utf-8")
        patch = mock.patch.object(check, "ROOT", self.project)
        patch.start()
        self.addCleanup(patch.stop)

    def capture(self, prepare: str = "", scene: str = "main.tscn", headless: bool = True) -> str:
        """Devuelve lo que se muestra. Solo debe haber imagen si la captura termina bien."""
        with contextlib.redirect_stdout(io.StringIO()) as shown:
            saved = capturar.capture(scene, self.output, prepare, headless)
        self.assertEqual(self.output.exists(), saved)
        return shown.getvalue()


class CaptureTest(CaptureCase):
    def test_rejects_a_scene_that_does_not_load(self):
        self.assertIn("no se puede cargar la escena otra.tscn", self.capture(scene="otra.tscn"))

    def test_preparation_runs_after_ready_and_does_not_need_types(self):
        self.assertIn("Ancho 50", self.capture(
            'var box = escena._box; print("Ancho ", box.size.x)'))

    def test_does_not_touch_the_real_user_data(self):
        real = self.output.parent / "real"
        real.mkdir()
        with mock.patch.dict(os.environ, {"APPDATA": str(real), "XDG_DATA_HOME": str(real)}):
            self.assertIn("Guardado", self.capture(
                'FileAccess.open("user://a.txt", FileAccess.WRITE).store_string("1")\n'
                'print("Guardado")'))
        self.assertEqual(list(real.iterdir()), [])

    def test_stops_when_time_runs_out(self):
        with mock.patch.object(capturar, "TIMEOUT", 2):
            self.assertIn("tiempo agotado (2 s)", self.capture("while true: pass"))

    def test_rejects_an_output_that_would_be_committed(self):
        self.assertEqual(capturar.output_problem(self.output), "")
        (self.project / "sub").mkdir()
        # En un worktree, .git es un archivo.
        (self.project / ".git").write_text("gitdir: x", encoding="utf-8")
        for path in [self.project / "a.png", self.project / "sub/a.png"]:
            with self.subTest(path):
                self.assertIn("dentro de un repositorio", capturar.output_problem(path))

    def test_rejects_an_output_that_cannot_be_saved(self):
        self.assertIn(".png", capturar.output_problem(self.output.with_suffix(".jpg")))
        self.assertIn("no existe la carpeta", capturar.output_problem(self.output.parent / "b/a.png"))


if __name__ == "__main__":
    unittest.main()
