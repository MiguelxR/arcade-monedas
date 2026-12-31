"""Tests de tools/mutar.py. Los ejecuta tools/check.py."""

import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check
import mutar

REPOSITORY = check.ROOT


class ProjectCase(unittest.TestCase):
    """Un proyecto temporal en lugar del juego."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.project = self.base / "project"
        patch = mock.patch.object(check, "ROOT", self.project)
        patch.start()
        self.addCleanup(patch.stop)

    def write(self, files: dict[str, str]) -> None:
        for path, text in files.items():
            (self.project / path).parent.mkdir(parents=True, exist_ok=True)
            (self.project / path).write_text(text, encoding="utf-8", newline="\n")


class BrokenLinesTest(unittest.TestCase):
    def broken(self, line: str, before: str = "") -> list[str]:
        text = f"{before}\n{line}\n"
        return [broken for _, broken in mutar.broken_lines(text, before.count("\n") + 2)]

    def test_breaks_numbers_comparisons_and_conditions(self):
        for line, expected in {
            "const A: Vector2 = Vector2(16.0, 8)": ["const A: Vector2 = Vector2(17.0, 8)",
                                                    "const A: Vector2 = Vector2(16.0, 9)"],
            "\tvar a: bool = b <= c": ["\tvar a: bool = b < c"],
            "\tif a and b:": ["\tif a or b:", "\tif not (a and b):"],
            "\twhile a:  # 1 < 2": ["\twhile not (a):  # 1 < 2"],
            "\tvar a: int = b if c else d": ["\tvar a: int = b if not (c) else d"],
        }.items():
            with self.subTest(line):
                self.assertEqual(self.broken(line), expected)

    def test_breaks_return_according_to_its_type(self):
        for kind, line, expected in [
            ("void", "\t\treturn", "\t\tpass"), ("bool", "\treturn a", "\treturn not (a)"),
            ("int", "\treturn a", "\treturn 0"), ("Rect2", "\treturn a", "\treturn Rect2()"),
            ("Array[Coin]", "\treturn a", "\treturn []"), ("Coin", "\treturn a", "\treturn null"),
        ]:
            with self.subTest(kind):
                self.assertEqual(self.broken(line, f"func f(x: int) -> {kind}:"), [expected])

    def test_leaves_the_rest_alone(self):
        for line in ["func f(a: Vector2) -> void:", '\tvar a: String = "1 < 2"', "## Si a < 1",
                     "\treturn f("]:
            with self.subTest(line):
                self.assertEqual(self.broken(line), [])


class ChangedLinesTest(ProjectCase):
    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false",
                        *arguments], cwd=self.project, check=True, capture_output=True)

    def commit(self, files: dict[str, str]) -> None:
        self.write(files)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def test_only_what_changes_in_the_game_since_the_common_commit(self):
        self.project.mkdir()
        self.git("init", "-q", "-b", "main")
        self.commit({"logic/a.gd": "a\nb\nc\nd\n", "scenes/a.gd": "a\n", "scenes/b.gd": "a\nb\n"})
        self.git("checkout", "-q", "-b", "pr")
        self.commit({"logic/a.gd": "a\nB\nc\nd\ne\n", "tests/a.gd": "a\n", "scenes/a.tscn": "a\n",
                     "scenes/b.gd": "a\n"})
        self.git("checkout", "-q", "main")
        self.commit({"scenes/a.gd": "otra\n"})
        self.git("checkout", "-q", "pr")
        self.write({"logic/new.gd": "a\nb\n"})
        self.assertEqual({path: lines for path, lines in mutar.changed_lines("main").items() if lines},
                         {"logic/a.gd": [2, 5], "logic/new.gd": [1, 2]})


class WrittenBreaksTest(ProjectCase):
    def parse(self, text: str) -> list[mutar.Break]:
        self.write({"a.gd": "\tuno\n\tdos\n\t\tdos\n", "b.gd": "tres\n"})
        return mutar.written_breaks(text, ["a.gd", "b.gd"])

    @staticmethod
    def change(path: str, before: str, after: str) -> str:
        return f"{path}\n<<<<<<<\n{before}=======\n{after}>>>>>>>\n"

    def test_applies_every_change_and_says_where(self):
        first, second = self.parse(
            "### Una\n" + self.change("a.gd", "\tdos\n", "\tDOS\n\tmás\n") + "\n"
            + self.change("a.gd", "\tuno\n", "") + self.change("b.gd", "tres\n", "TRES\n")
            + "\n### Otra\n" + self.change("b.gd", "tres\n", "3\n"))
        self.assertEqual(first, mutar.Break(
            "Una", {"a.gd": "\tDOS\n\tmás\n\t\tdos\n", "b.gd": "TRES\n"}))
        self.assertEqual(second, mutar.Break("Otra", {"b.gd": "3\n"}))
        self.assertIn("b.gd:1\n      - tres\n      + 3", mutar.describe(second))

    def test_explains_what_cannot_be_applied(self):
        for text, problem in {
            self.change("a.gd", "uno\n", "x\n"): "aparecen 0 veces",
            self.change("c.gd", "uno\n", "x\n"): "no existe c.gd",
            self.change("../a.gd", "uno\n", "x\n"): "no existe ../a.gd",
            self.change("b.gd", "tres\n", "tres\n"): "no cambia nada",
            self.change("b.gd", "", "x\n"): "faltan las líneas de antes",
            self.change("b.gd", "tres\n", "x\n") + "b.gd\n<<<<<<<\n": "no sigue el formato",
        }.items():
            with self.subTest(problem):
                self.assertIn(problem, self.parse("### Una\n" + text)[0].problem)
        self.assertIn("debe empezar por", self.parse(self.change("b.gd", "tres\n", "x\n"))[0].problem)


class CleanSuiteTest(ProjectCase):
    def test_stops_if_the_suite_already_fails(self):
        for clean, reason in [(mutar.Result(["test_a"], tests=1), "test_a"),
                              (mutar.Result(problem="no compila"), "no compila")]:
            with (self.subTest(reason), mock.patch.object(mutar, "prepare_project"),
                  mock.patch.object(mutar, "run_tests", return_value=clean),
                  mock.patch.object(mutar, "try_break") as try_break):
                with self.assertRaisesRegex(SystemExit, f"sin roturas: {reason}"):
                    mutar.run_breaks([mutar.Break("cualquiera")], [])
                try_break.assert_not_called()


class TryBreakTest(ProjectCase):
    def test_restores_the_copy_for_the_next_break(self):
        self.write({"a.gd": "bien\n"})
        code = self.project / "a.gd"
        with mock.patch.object(mutar, "run_tests", side_effect=lambda copy: code.read_text(encoding="utf-8")):
            self.assertEqual(mutar.try_break(self.project, mutar.Break("x", {"a.gd": "rota\n"})), "rota\n")
        self.assertEqual(code.read_bytes(), b"bien\n")


class TimeoutTest(ProjectCase):
    def test_an_endless_loop_does_not_stop_the_rest(self):
        # En el lugar de GUT, para no esperar a que importe y arranque.
        self.write({"project.godot": "config_version=5\n", "addons/gut/gut_cmdln.gd":
                    "extends SceneTree\nfunc _init() -> void:\n\twhile true:\n\t\tpass\n"})
        with mock.patch.object(mutar, "TIMEOUT", 2):
            self.assertEqual(mutar.run_tests(self.project).problem, "tiempo agotado (2 s)")


class RunTest(ProjectCase):
    """Con Godot y GUT de verdad."""

    CODE = ("class_name Sum\nextends RefCounted\n\n\nstatic func one(a: int) -> int:\n\treturn a + 1\n\n\n"
            "static func two(a: int) -> int:\n\treturn a + 2\n")
    TEST = ("extends GutTest\n\n\nfunc test_one() -> void:\n\tassert_eq(Sum.one(1), 2)\n\n\n"
            "func test_two() -> void:\n\tSum.two(1)\n\tassert_true(true)\n")

    def setUp(self):
        super().setUp()
        shutil.copytree(REPOSITORY / "addons/gut", self.project / "addons/gut")
        shutil.copyfile(REPOSITORY / ".gutconfig.json", self.project / ".gutconfig.json")
        self.write({"project.godot": "config_version=5\n[debug]\ngdscript/warnings/unused_parameter=2\n",
                    "logic/sum.gd": self.CODE,
                    "tests/test_sum.gd": self.TEST})
        self.real = self.base / "real"
        self.real.mkdir()
        patch = mock.patch.dict(os.environ, {"APPDATA": str(self.real), "XDG_DATA_HOME": str(self.real)})
        patch.start()
        self.addCleanup(patch.stop)

    def run_breaks(self, breaks: list[mutar.Break]) -> tuple[list[mutar.Result], str]:
        files = [path.relative_to(self.project).as_posix()
                 for path in self.project.rglob("*") if path.is_file()]
        with contextlib.redirect_stdout(io.StringIO()) as shown, mock.patch.object(mutar, "COPIES", 3):
            results = mutar.run_breaks(breaks, files)
            mutar.show(breaks, results)
        return results, shown.getvalue()

    def changed(self, name: str, before: str, after: str) -> mutar.Break:
        self.assertIn(before, self.CODE)
        return mutar.Break(name, {"logic/sum.gd": self.CODE.replace(before, after)})

    def test_classifies_each_break(self):
        results, shown = self.run_breaks([
            self.changed("detectada", "a + 1", "a + 3"),
            self.changed("no detectada", "a + 2", "a + 3"),
            self.changed("no compila", "a + 2", "nada"),
            self.changed("error al ejecutar", "a + 2", "[][a]"),
            mutar.Break("faltan tests", {"tests/test_sum.gd": self.TEST.replace("func test_two", "func two")}),
            mutar.Break("sin comprobaciones", {"tests/test_sum.gd": self.TEST.replace("\tassert_true(true)\n", "")}),
            mutar.Break("no se aplica", problem="no existe"),
            self.changed("deja un aviso", "a + 1", "1"),
        ])
        self.assertEqual([result.failed for result in results[:2]], [["test_one"], []])
        self.assertEqual([result.problem for result in results[:2]], ["", ""])
        for result, problem in zip(results[2:], [
                "no compila", "", "solo se ejecutan 1 de 2", "ningún test falla, pero", "no existe", ""]):
            self.assertIn(problem, result.problem)
        # GUT convierte en fallo del test los errores que aparecen al ejecutar.
        self.assertEqual(results[3].failed, ["test_two"])
        self.assertEqual(results[-1].failed, ["test_one"])
        self.assertIn("NO DETECTADAS: 1\n  no detectada\n    logic/sum.gd:10\n", shown)
        self.assertIn("cuentan como detectadas: 4", shown)
        self.assertIn("\nDETECTADAS: 3", shown)
        self.assertEqual(list(self.real.iterdir()), [])
        self.assertEqual((self.project / "logic/sum.gd").read_text(encoding="utf-8"), self.CODE)


if __name__ == "__main__":
    unittest.main()
