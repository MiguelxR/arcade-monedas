"""Tests de tools/tecnologia.py: qué es un test y qué está protegido en este proyecto."""

import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import check_pr
import tecnologia


class TestFunctionsTest(unittest.TestCase):
    """Qué cuenta como cambiar un test existente."""

    BASE = ("const LIMIT := 1\n\n\nfunc test_a(\n\tn = 1,\n) -> void:\n\tvar s := \"#1\"\n\n"
            "\tassert_eq(n, 1)\n\n\nfunc test_b() -> void:\n\tassert_true(true)\n")

    def changed(self, after: str, spec: str = "") -> str:
        return "\n".join(check_pr.changed_tests(
            Counter(tecnologia.tests_in("a.gd", self.BASE)),
            Counter(tecnologia.tests_in("b.gd", after)), spec))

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


class ProjectFilesTest(unittest.TestCase):
    def test_controls_are_protected(self):
        for path in [".github/CODEOWNERS", "tools/check.py", "addons/gut/gut.gd",
                     ".claude/skills/verificar/SKILL.md", "AGENTS.md", "CLAUDE.md",
                     ".gutconfig.json", "requirements-dev.txt"]:
            with self.subTest(path):
                spec = f"Archivos que se pueden tocar:\n\n- `{path}`\n"
                self.assertIn(f"{path} valida tu trabajo", "".join(check_pr.spec_problems(spec)))

    def test_uid_goes_with_its_script(self):
        spec = "Archivos que se pueden tocar:\n\n- `logic/a.gd`\n"
        self.assertEqual(check_pr.code_problems(["logic/a.gd", "logic/a.gd.uid"], spec, set()), [])
        self.assertTrue(check_pr.code_problems(["logic/b.gd.uid"], spec, set()))

    def test_criterion_needs_a_test_that_runs(self):
        spec = "| C-1 | Suma | R-05 | `test_a` |\n"
        for source, missing in [("func test_a() -> void:\n\tpass\n", False),
                                ("# func test_a() -> void:\n", True)]:
            names = {name for name, _ in tecnologia.tests_in("a.gd", source)}
            self.assertEqual(bool(check_pr.code_problems([], spec, names)), missing)

    def test_only_the_files_that_gut_runs_have_tests(self):
        with tempfile.TemporaryDirectory() as folder:
            tests = Path(folder, "tests/unit")
            tests.mkdir(parents=True)
            for name in ["test_a.gd", "a.gd", "test_a.gd.uid"]:
                (tests / name).write_text("x", encoding="utf-8")
            (Path(folder) / "test_b.gd").write_text("x", encoding="utf-8")
            subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
            found = subprocess.run(
                ["git", "ls-files", "--others", "--", *tecnologia.TEST_FILES], cwd=folder,
                check=True, capture_output=True, encoding="utf-8").stdout.split()
        self.assertEqual(found, ["tests/unit/test_a.gd"])


if __name__ == "__main__":
    unittest.main()
