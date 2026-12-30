"""Tests de las herramientas de tools/. Los ejecuta tools/check.py."""

import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import capturar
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


class CaptureTest(unittest.TestCase):
    """Con Godot de verdad y un proyecto temporal. Sin pantalla solo se prueban los errores."""

    PROJECT = """config_version=5
[debug]
gdscript/warnings/untyped_declaration=2
gdscript/warnings/unsafe_property_access=2
gdscript/warnings/unsafe_method_access=2
[rendering]
renderer/rendering_method="gl_compatibility"
"""
    SCRIPT = "extends Node2D\n@onready var _box: ColorRect = $Box\n"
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

    def test_rejects_a_scene_that_does_not_load(self):
        self.assertIn("no se puede cargar la escena otra.tscn", self.capture(scene="otra.tscn"))

    def test_rejects_a_preparation_with_errors(self):
        self.assertIn("Parse Error", self.capture("escena.visible ="))
        # Al dibujar, Godot sigue tras este error y termina con código 0.
        self.assertIn("Nonexistent function 'missing'",
                      self.capture("escena.missing()", headless=os.name != "nt"))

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

    @unittest.skipUnless(os.name == "nt", "El CI no tiene pantalla")
    def test_saves_what_the_scene_draws(self):
        self.capture(headless=False)
        self.assertTrue(self.output.read_bytes().startswith(b"\x89PNG"))

    @unittest.skipUnless(os.name == "nt", "El CI no tiene pantalla")
    def test_rejects_an_empty_image(self):
        self.assertIn("un solo color", self.capture("escena.hide()", headless=False))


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


class TestFunctionsTest(unittest.TestCase):
    """Qué cuenta como cambiar un test existente."""

    BASE = ("const LIMIT := 1\n\n\nfunc test_a(\n\tn = 1,\n) -> void:\n\tvar s := \"#1\"\n\n"
            "\tassert_eq(n, 1)\n\n\nfunc test_b() -> void:\n\tassert_true(true)\n")

    def changed(self, after: str, spec: str = "") -> str:
        return "\n".join(check_pr.changed_tests(
            check_pr.test_functions(self.BASE), check_pr.test_functions(after), spec))

    def test_accepts_moving_adding_comments_and_helpers(self):
        start = self.BASE.index("func test_b")
        moved = self.BASE[start:] + "\n\nfunc test_c() -> void:\n\tpass\n\n\n" + self.BASE[:start]
        for after in [moved, self.BASE.replace("\tassert_eq", "# Nota\n\tassert_eq"),
                      self.BASE.replace("LIMIT := 1", "LIMIT := 2")]:
            with self.subTest(after):
                self.assertEqual(self.changed(after), "")

    def test_rejects_changing_or_disabling_a_test(self):
        for after in [self.BASE.replace("(n, 1)", "(n, n)"), self.BASE.replace("#1", "#2"),
                      self.BASE.replace("\tassert_eq(n, 1)\n", ""),
                      self.BASE.replace("\tassert_eq", "\t# assert_eq"),
                      self.BASE.replace("func test_a", "func skip_test_a"),
                      '"""\n' + self.BASE.replace("func test_b", '"""\nfunc test_b')]:
            with self.subTest(after):
                self.assertIn("test_a ya existía", self.changed(after))
                self.assertNotIn("test_b", self.changed(after))

    def test_accepts_a_change_named_in_the_spec(self):
        after = self.BASE.replace("(n, 1)", "(n, 2)")
        self.assertEqual(self.changed(after, "- `test_a` espera 2."), "")
        self.assertIn("test_a", self.changed(after, "- `test_a_b` y `test_a.gd`"))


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

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false",
             *arguments], check=True, capture_output=True, encoding="utf-8").stdout

    def last_commit(self, *arguments: str) -> str:
        return self.git("log", "-1", "--format=%H", *arguments).strip()

    def commit(self, files: dict[str, str]) -> None:
        for path, text in files.items():
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as file:
                file.write(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def problems(self, issue: str = "2. Puntos", cited: str = "") -> str:
        cited = cited or self.last_commit("main", "specs/2/spec.md")
        pull = {"body": f"**Issue:** {issue}\r\n**Especificación (commit):** `{cited}` (`a.md`)\r\n",
                "reviews": []}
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

    def test_spec_cannot_allow_the_controls(self):
        for path in [".github/CODEOWNERS", "tools/check.py", "addons/gut/gut.gd",
                     ".claude/skills/verificar/SKILL.md", "AGENTS.md"]:
            with self.subTest(path):
                self.commit({"specs/3/spec.md": SPEC.replace("logic/score.gd", path)})
                self.assertIn(f"{path} valida tu trabajo", self.problems())

    def test_code_must_cite_the_latest_spec_commit(self):
        old = self.last_commit("main")
        self.git("checkout", "-q", "main")
        self.commit({"specs/2/spec.md": SPEC + "\nCorregida.\n"})
        latest = self.last_commit("main")
        self.commit({"docs/a.md": "Otro cambio posterior."})
        self.git("checkout", "-q", "pr")
        self.commit(self.CODE | self.TESTS)
        self.assertNotIn("no cita", self.problems(cited=latest))
        for cited in [old, latest[:7], "pendiente"]:
            with self.subTest(cited):
                self.assertIn(f"pon {latest}", self.problems(cited=cited))

    def test_existing_tests_are_compared_with_the_common_commit(self):
        path = "tests/unit/test_player.gd"
        self.git("checkout", "-q", "main")
        self.commit({path: "func test_old() -> void:\n\tpass\n"})
        self.git("checkout", "-q", "-B", "pr")
        self.commit(self.CODE | self.TESTS)
        self.git("checkout", "-q", "main")
        self.commit({path: "func test_old() -> void:\n\tassert_true(true)\n"})
        self.assertNotIn("test_old", self.problems())
        self.git("checkout", "-q", "pr")
        # GUT no ejecuta los archivos que no empiezan por test_.
        self.git("mv", path, "tests/unit/player.gd")
        self.git("commit", "-q", "-m", "x")
        self.assertIn("test_old ya existía", self.problems())

    def test_without_issue_the_maintainer_decides(self):
        self.commit(self.CODE)
        self.assertIn("@MiguelxR", self.problems("vía rápida"))


if __name__ == "__main__":
    unittest.main()
