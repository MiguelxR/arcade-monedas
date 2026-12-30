"""Tests de tools/check.py. Los ejecuta él mismo."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check


class LogicTest(unittest.TestCase):
    def problems(self, code: str) -> list[str]:
        return check.logic_problems({"logic/a.gd": code})

    def test_rejects_nodes_input_and_files(self):
        for code in ["extends Node2D", "var a: Timer", "Input.get_vector()", "OS.execute()",
                     "FileAccess.open(p, 1)", "var s := load(p)", 'const S = preload("res://a.gd")',
                     'extends "res://scenes/main.gd"', "Engine.get_main_loop()"]:
            with self.subTest(code):
                self.assertTrue(self.problems(code))

    def test_accepts_pure_code(self):
        self.assertEqual(self.problems(
            'class_name A\nextends RefCounted\n## Sin Node ni Input.\nenum Kind { ONE }\n'
            'const MAX_SPEED: float = PI\nvar kind: Kind\nvar text: String = "Node # Input"\n'
            "var other: A\nfunc reload() -> void:\n\tpass\n"), [])


class UserPathTest(unittest.TestCase):
    def problems(self, code: str) -> list[str]:
        return check.user_path_problems({"tests/a.gd": code})

    def test_rejects_the_real_path(self):
        for code in ['var p = "user://high_score.txt"', "var p = 'user://a.txt'",
                     "HighScoreFile.DEFAULT_PATH", "OS.get_user_data_dir()"]:
            with self.subTest(code):
                self.assertTrue(self.problems(code))

    def test_accepts_a_path_per_run(self):
        self.assertEqual(self.problems(
            '## `user://` se comparte.\nvar p = "user://a_%d.txt" % OS.get_process_id()'), [])


class UserDataTest(unittest.TestCase):
    """Con Godot de verdad. La carpeta «real» también es temporal: si falla, no toca el récord."""

    SCRIPT = """extends SceneTree
func _init() -> void:
	quit()
	FileAccess.open("user://high_score.txt", FileAccess.WRITE).store_string("1")
	print("Guardado en ", OS.get_user_data_dir())
"""

    def test_godot_writes_in_a_folder_that_is_deleted(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            for name in ["real", "project"]:
                (base / name).mkdir()
            (base / "project/project.godot").write_text("config_version=5\n", encoding="utf-8")
            (base / "project/save.gd").write_text(self.SCRIPT, encoding="utf-8")
            real = {"APPDATA": str(base / "real"), "XDG_DATA_HOME": str(base / "real")}
            with (mock.patch.dict(os.environ, real), mock.patch.object(check, "ROOT", base / "project"),
                  mock.patch.object(tempfile, "tempdir", folder)):
                saved = check.run_godot("Guardar", ["-s", "res://save.gd"],
                                        f"Guardado en {base.as_posix()}")
            self.assertTrue(saved)
            self.assertEqual(list((base / "real").iterdir()), [])
            self.assertEqual({path.name for path in base.iterdir()}, {"real", "project"})


class ProjectTest(unittest.TestCase):
    def test_rejects_only_the_editor_header(self):
        self.assertTrue(check.project_problems("; Engine configuration file.\nconfig_version=5\n"))
        self.assertEqual(check.project_problems("config_version=5\n"), [])


class UidTest(unittest.TestCase):
    def test_accepts_pairs(self):
        self.assertEqual(check.uid_problems({"a.gd", "a.gd.uid", "a.tscn"}), [])

    def test_rejects_a_script_without_uid(self):
        self.assertIn("falta a.gd.uid", "".join(check.uid_problems({"a.gd"})))

    def test_rejects_a_loose_uid(self):
        self.assertIn("a.gd.uid no tiene script", "".join(check.uid_problems({"a.gd.uid"})))


if __name__ == "__main__":
    unittest.main()
