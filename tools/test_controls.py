"""Tests de los controles de check.py y check_pr.py. Los ejecuta tools/check.py."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check
import check_pr

SPEC = """
| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Suma 1 | R-05 | `test_adds_one` |
| C-2 | Suma 2 | R-05 | `test_adds_two` (existente, modificado) |

## Diseño

Se apoya en `scenes/player.gd`, que no cambia.

Archivos que se pueden tocar:

- `logic/score.gd` (nuevo)
- Los `.uid` que genera Godot

## Fuera de alcance

- `scenes/coin.gd`
"""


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


class ExceptionTest(unittest.TestCase):
    REVIEW = {"author": {"login": "MiguelxR"}, "state": "APPROVED", "commit": {"oid": "abc"},
              "includesCreatedEdit": False, "body": "Sin especificación: son reglas."}

    def test_accepts_the_maintainer_review(self):
        self.assertTrue(check_pr.maintainer_exception([self.REVIEW], "abc"))

    def test_rejects_any_other_review(self):
        for change in [{"author": {"login": "miguelxr-agente"}}, {"state": "COMMENTED"},
                       {"state": "DISMISSED"}, {"commit": {"oid": "old"}}, {"body": "Bien"},
                       {"includesCreatedEdit": True}]:
            with self.subTest(change):
                self.assertFalse(check_pr.maintainer_exception([self.REVIEW | change], "abc"))


class PullRequestTest(unittest.TestCase):
    """Sobre un repositorio real y temporal, para probar también el diff."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.git("init", "-q", "-b", "main")
        self.commit({"specs/2/spec.md": SPEC, "scenes/player.gd": "extends Area2D\n" * 9})
        self.git("checkout", "-q", "-b", "pr")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c",
                        "core.autocrlf=false", *arguments], check=True, capture_output=True)

    def commit(self, files: dict[str, str]) -> None:
        for path, text in files.items():
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as file:
                file.write(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def problems(self, issue: str = "2. Puntos") -> str:
        pull = {"body": f"**Issue:** {issue}\n", "reviews": []}
        return "\n".join(check_pr.check(pull, "pr", "main")[1])

    CODE = {"logic/score.gd": "", "logic/score.gd.uid": ""}
    TESTS = {"tests/unit/test_score.gd": "func test_adds_one() -> void:\nfunc test_adds_two() -> void:\n"}

    def test_code_within_the_spec_passes(self):
        self.git("checkout", "-q", "main")
        self.commit(self.TESTS)
        self.git("checkout", "-q", "-B", "pr")
        self.commit(self.CODE)
        self.assertEqual(self.problems(), "")

    def test_file_outside_the_list_fails(self):
        self.commit(self.CODE | self.TESTS)
        self.assertIn("tests/unit/test_score.gd no está en la lista", self.problems())

    def test_out_of_scope_paths_are_not_allowed(self):
        self.commit(self.CODE | {"scenes/coin.gd": "", "scenes/player.gd": ""})
        self.assertIn("scenes/coin.gd", self.problems())
        self.assertIn("scenes/player.gd", self.problems())

    def test_moving_a_file_outside_the_list_fails(self):
        os.makedirs("logic")
        self.git("mv", "scenes/player.gd", "logic/score.gd")
        self.git("commit", "-q", "-m", "x")
        self.assertIn("scenes/player.gd", self.problems())

    def test_pr_cannot_widen_its_own_list(self):
        wider = SPEC.replace("- `logic/score.gd` (nuevo)", "- `logic/a.gd`\n- `specs/2/spec.md`")
        self.commit({"logic/a.gd": "", "specs/2/spec.md": wider})
        self.assertIn("logic/a.gd", self.problems())

    def test_missing_criterion_test_fails(self):
        self.commit(self.CODE | {"tests/unit/test_score.gd":
                                 "func test_adds_one() -> void:\n# func test_adds_two()\n"})
        self.assertIn("C-2: no existe test_adds_two", self.problems())
        self.assertNotIn("C-1", self.problems())

    def test_code_without_an_approved_spec_fails(self):
        self.commit(self.CODE)
        self.assertIn("specs/3/spec.md no está en main", self.problems("3. Otra"))

    def test_spec_pr_contains_only_the_spec(self):
        self.commit({"specs/3/spec.md": SPEC})
        self.assertEqual(self.problems("3. Otra"), "")
        self.commit({"docs/domain-rules.md": "R-99"})
        self.assertIn("specs/3/spec.md no está en main", self.problems("3. Otra"))

    def test_spec_that_cannot_be_checked_fails(self):
        self.commit({"specs/3/spec.md": "| C-1 | Suma 1 | R-05 | A mano |\n"})
        self.assertIn("Archivos que se pueden tocar", self.problems())
        self.assertIn("C-1 no nombra su test", self.problems())

    def test_without_issue_the_maintainer_decides(self):
        self.commit(self.CODE)
        self.assertIn("@MiguelxR", self.problems("vía rápida"))


if __name__ == "__main__":
    unittest.main()
