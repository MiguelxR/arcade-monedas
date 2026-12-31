"""Tests de tools/check_pr.py. Se copian con él: usan una tecnología inventada, no la del proyecto."""

import os
import re
import subprocess
import tempfile
import unittest
from unittest import mock

import check_pr

SPEC = """
| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Suma 1 | R-05 | «suma.txt > suma uno» |
| C-2 | Suma 2 | R-05 | «suma.txt > suma dos» (existente, modificado) |

## Diseño

Se apoya en `codigo/jugador.x`, que no cambia.

Archivos que se pueden tocar:

- `codigo/suma.x` (nuevo)

## Fuera de alcance

- `codigo/otro.x`

## Riesgos y preguntas abiertas

Al fusionar se aprueban estas interpretaciones:

1. **Un empate no suma** (C-1). Dura
   2 s:
   - como el resto.
2. **Sin puntos se parte de 0.**

Riesgo: ninguno.
"""


class FakeTechnology:
    """Un test es una línea «nombre: contenido» y se cita «archivo > nombre». OMITIR los desactiva."""

    MAINTAINER = "jefe"
    LINEAR_TEAM = "EQ"
    PROTECTED = ("controles/", "NORMAS.md")
    TEST_FILES = [":(glob)pruebas/**/*.txt"]

    @staticmethod
    def tests_in(path: str, source: str) -> list[tuple[str, str]]:
        file, state = path.rpartition("/")[2], "OMITIR" if "OMITIR" in source else ""
        return [(f"{file} > {name}", state + content)
                for name, content in re.findall(r"^(.+): (.+)$", source, re.MULTILINE)]

    @staticmethod
    def cited_tests(text: str) -> list[str]:
        return re.findall(r"«([^»]+ > [^»]+)»", text)

    @staticmethod
    def main_file(file: str) -> str:
        return file.removesuffix(".extra")


class ProcessCase(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(check_pr, "tecnologia", FakeTechnology)
        patch.start()
        self.addCleanup(patch.stop)


class ExceptionTest(ProcessCase):
    REVIEW = {"author": {"login": "jefe"}, "state": "APPROVED", "commit": {"oid": "abc"},
              "includesCreatedEdit": False, "body": "Sin especificación: son reglas."}

    def test_accepts_the_maintainer_review(self):
        self.assertTrue(check_pr.maintainer_exception([self.REVIEW], "abc"))

    def test_rejects_any_other_review(self):
        for change in [{"author": {"login": "agente"}}, {"state": "COMMENTED"},
                       {"state": "DISMISSED"}, {"commit": {"oid": "old"}}, {"body": "Bien"},
                       {"includesCreatedEdit": True}]:
            with self.subTest(change):
                self.assertFalse(check_pr.maintainer_exception([self.REVIEW | change], "abc"))


class PullRequestTest(ProcessCase):
    """Sobre un repositorio real y temporal, para probar también el diff."""

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.git("init", "-q", "-b", "main")
        self.commit({"specs/2/spec.md": SPEC, "codigo/jugador.x": "código\n" * 9})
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

    def problems(self, issue: str = "2. Puntos", cited: str = "", link: str = "Fixes EQ-2",
                 title: str = "x", branch: str = "pr", reviews: tuple = ()) -> str:
        cited = cited or self.last_commit("main", "specs/2/spec.md")
        pull = {"body": f"**Issue:** {issue}\r\n**Especificación (commit):** `{cited}` (`a.md`)\r\n"
                        f"\r\n{link}\r\n\r\n## Qué cambia\r\n",
                "title": title, "headRefName": branch, "reviews": list(reviews)}
        return "\n".join(check_pr.check(pull, "pr", "main")[1])

    def start_with(self, files: dict[str, str]) -> None:
        """La rama de la PR parte de una base que ya tiene estos archivos."""
        self.git("checkout", "-q", "main")
        self.commit(files)
        self.git("checkout", "-q", "-B", "pr")

    CODE = {"codigo/suma.x": "", "codigo/suma.x.extra": ""}
    TESTS = {"pruebas/suma.txt": "suma uno: 1\nsuma dos: 2\n"}

    def test_code_within_the_spec_passes(self):
        self.start_with(self.TESTS)
        self.commit(self.CODE)
        self.assertEqual(self.problems(), "")

    def test_file_outside_the_list_fails(self):
        self.commit(self.CODE | self.TESTS)
        self.assertIn("pruebas/suma.txt no está en la lista", self.problems())

    def test_out_of_scope_paths_are_not_allowed(self):
        self.commit(self.CODE | {"codigo/otro.x": "", "codigo/jugador.x": ""})
        self.assertIn("codigo/otro.x", self.problems())
        self.assertIn("codigo/jugador.x", self.problems())

    def test_moving_a_file_outside_the_list_fails(self):
        self.git("mv", "codigo/jugador.x", "codigo/suma.x")
        self.git("commit", "-q", "-m", "x")
        self.assertIn("codigo/jugador.x", self.problems())

    def test_pr_cannot_widen_its_own_list(self):
        wider = SPEC.replace("- `codigo/suma.x` (nuevo)", "- `codigo/a.x`\n- `specs/2/spec.md`")
        self.commit({"codigo/a.x": "", "specs/2/spec.md": wider})
        self.assertIn("codigo/a.x", self.problems())

    def test_missing_criterion_test_fails(self):
        self.commit(self.CODE | {"pruebas/suma.txt": "suma uno: 1\n"})
        self.assertIn("C-2: no existe suma.txt > suma dos", self.problems())
        self.assertNotIn("C-1", self.problems())

    def test_code_without_an_approved_spec_fails(self):
        self.commit(self.CODE)
        self.assertIn("specs/3/spec.md no está en main", self.problems("3. Otra"))

    def test_spec_pr_contains_only_the_spec(self):
        self.commit({"specs/3/spec.md": SPEC})
        self.assertEqual(self.problems("3. Otra", link="Part of EQ-3"), "")
        self.commit({"docs/reglas.md": "R-99"})
        self.assertIn("specs/3/spec.md no está en main", self.problems("3. Otra"))

    def test_spec_that_cannot_be_checked_fails(self):
        self.commit({"specs/3/spec.md": "| C-1 | Suma 1 | R-05 | A mano |\n"})
        self.assertIn("Archivos que se pueden tocar", self.problems())
        self.assertIn("C-1 no nombra su test", self.problems())

    def test_spec_with_an_interpretation_that_nobody_would_check_fails(self):
        second = "2. **Sin puntos se parte de 0.**"
        for before, after, problem in [
                (second, "- **Sin puntos.**", "interpretación sin numerar: «- **Sin puntos.**»"),
                (second, "\n**Sin puntos.**", "interpretación sin numerar: «**Sin puntos.**»"),
                (second, "\nInterpretación: sin puntos.", "interpretación sin numerar: «Interp"),
                (second, "1. **Sin puntos.**", "I-1 está repetido"),
                ("| C-2 |", "| C-1 |", "C-1 está repetido"),
                ("## Riesgos y preguntas abiertas", "## Notas", "no hay sección")]:
            with self.subTest(after):
                self.commit({"specs/3/spec.md": SPEC.replace(before, after)})
                self.assertIn(problem, self.problems())

    def test_spec_cannot_allow_the_controls(self):
        for path in ["controles/a.x", "NORMAS.md"]:
            with self.subTest(path):
                self.commit({"specs/3/spec.md": SPEC.replace("codigo/suma.x", path)})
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
        path = "pruebas/viejo.txt"
        self.start_with({path: "resta: 1\n"})
        self.commit(self.CODE | self.TESTS)
        self.git("checkout", "-q", "main")
        self.commit({path: "resta: 2\n"})
        self.assertNotIn("ya existía", self.problems())
        self.git("checkout", "-q", "pr")
        # Con otra extensión ya no se ejecuta.
        self.git("mv", path, "pruebas/viejo.md")
        self.git("commit", "-q", "-m", "x")
        self.assertIn("viejo.txt > resta ya existía", self.problems())

    def test_same_name_in_two_files_is_two_tests(self):
        self.start_with({"pruebas/a.txt": "resta: 1\n", "pruebas/b.txt": "resta: 1\n"})
        self.commit({"pruebas/b.txt": "resta: 2\n"})
        self.assertIn("b.txt > resta ya existía", self.problems())
        self.assertNotIn("a.txt > resta", self.problems())

    def test_disabling_a_test_from_outside_fails(self):
        self.start_with({"pruebas/a.txt": "resta: 1\n"})
        self.commit({"pruebas/a.txt": "OMITIR\nresta: 1\n"})
        self.assertIn("a.txt > resta ya existía", self.problems())

    def test_accepts_a_change_named_in_the_spec(self):
        self.start_with(self.TESTS)
        self.commit({"pruebas/suma.txt": "suma uno: 1\nsuma dos: 3\n"})
        self.assertNotIn("ya existía", self.problems())

    def test_fails_if_no_test_of_the_base_is_recognized(self):
        self.start_with({"pruebas/a.txt": "otro formato\n"})
        self.commit(self.CODE | self.TESTS)
        self.assertIn("no reconoce ningún test", self.problems())

    def test_without_issue_the_maintainer_decides(self):
        self.commit(self.CODE)
        self.assertIn("@jefe", self.problems("vía rápida"))

    def test_code_links_its_issue_once_and_closes_it(self):
        self.start_with(self.TESTS)
        self.commit(self.CODE)
        for link in ["", "Part of EQ-2", "Closes EQ-2", "Fixes EQ-3", "Fixes EQ-22", "Fixes OTRO-2",
                     "<!-- Fixes EQ-2 -->", "Fixes EQ-2, EQ-3"]:
            with self.subTest(link):
                self.assertIn("pon «Fixes EQ-2»", self.problems(link=link))

    def test_spec_links_its_issue_without_closing_it(self):
        self.commit({"specs/3/spec.md": SPEC})
        self.assertIn("pon «Part of EQ-3»", self.problems("3. Otra", link="Fixes EQ-3"))
        for issue, link in [("2. Puntos", "Part of EQ-2"), ("ninguna", "")]:
            with self.subTest(issue):
                self.assertIn("debe empezar por «3.»", self.problems(issue, link=link))

    def test_any_other_link_fails(self):
        self.start_with(self.TESTS)
        self.commit(self.CODE)
        words = check_pr.LINK_WORDS.split("|")
        for extra in [*(f"{word} OTRO-3" for word in words), "Fixes EQ-2", "eq-3", "_EQ-3_",
                      "skip EQ-2", "EQ-NEW", "FIXES: otro-3", "Fixes [OTRO-3](x)",
                      "Fixes https://linear.app/a/issue/OTRO-3/fixes",
                      "https://linear.app/a/issue/OTRO-3"]:
            with self.subTest(extra):
                self.assertIn("en la descripción", self.problems(link=f"Fixes EQ-2\r\n\r\n{extra}"))
                self.assertIn("en el título", self.problems(title=extra))
        self.assertIn("sobra «Fixes OTRO-3, OTRO-4 and OTRO-5»",
                      self.problems(title="Fixes OTRO-3, OTRO-4 and OTRO-5"))
        self.assertIn("en el nombre de la rama", self.problems(branch="ana/eq-2-puntos"))

    def test_text_that_is_not_a_link_passes(self):
        self.start_with(self.TESTS)
        self.commit(self.CODE)
        for text in ["fix: lee UTF-8", "C-1 y R-05", "Fixes EQ-N", "SEQ-3", "prefix OTRO-3"]:
            with self.subTest(text):
                self.assertEqual(self.problems(title=text), "")

    def test_without_issue_no_link_is_allowed_even_if_accepted(self):
        self.commit(self.CODE)
        review = ExceptionTest.REVIEW | {"commit": {"oid": "pr"}}
        self.assertEqual(self.problems("ninguna", link="", reviews=(review,)), "")
        self.assertIn("sobra «Fixes EQ-2»", self.problems("ninguna", reviews=(review,)))


if __name__ == "__main__":
    unittest.main()
