"""Tests de tools/check_pr.py. Se copian con él: usan una tecnología inventada, no la del proyecto."""

import contextlib
import io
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
    RULE_FILES = {"docs/normas.txt": "", "docs/tareas.txt": ""}

    @staticmethod
    def tests_in(path: str, source: str) -> list[tuple[str, str]]:
        file, state = path.rpartition("/")[2], "OMITIR" if "OMITIR" in source else ""
        return [(f"{file} > {name}", state + content)
                for name, content in re.findall(r"^(.+): (.+)$", source, re.MULTILINE)]

    @staticmethod
    def cited_tests(text: str) -> list[str]:
        return re.findall(r"«([^»]+ > [^»]+)»", text)

    @staticmethod
    def rules_in(path: str, source: str, issue: str,
                 others: frozenset[str]) -> tuple[list[str], dict[str, str], list[str]]:
        """Una regla es una línea «nombre issue: contenido». «?» indica que no está confirmada."""
        lines = source.split("\n")
        own = {line.split()[0]: line for line in lines if re.match(rf"\S+ {issue}: ", line)}
        rows = own | {line.split()[0]: line for line in lines if line.split(" ")[0] in others}
        return ([line.partition(":")[0] if line in rows.values() else line
                 for line in lines if line not in own.values()], rows,
                [f"{name} sin confirmar" for name, line in rows.items() if "?" in line])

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
        self.first = self.last_commit()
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
        return "\n".join(self.check(issue, cited, link, title, branch, reviews)[1])

    def check(self, issue: str, cited: str = "", link: str = "", title: str = "x",
              branch: str = "pr", reviews: tuple = ()) -> tuple[str, list[str]]:
        cited = cited or self.last_commit("main", "specs/2/spec.md")
        pull = {"body": f"**Issue:** {issue}\r\n**Especificación (commit):** `{cited}` (`a.md`)\r\n"
                        f"\r\n{link}\r\n\r\n## Qué cambia\r\n",
                "title": title, "headRefName": branch, "reviews": list(reviews)}
        return check_pr.check(pull, "pr", "main")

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

    RULES = {"docs/normas.txt": "Normas\nN-1 2: a\nN-2 3: b\nN-3 3: c\n",
             "docs/tareas.txt": "T-2 2: x\nT-3 3: y\n"}
    NEW_RULES = {"docs/normas.txt": "Normas\nN-1 2: a\nN-2 3: B\nN-4 3: d\n",
                 "docs/tareas.txt": "T-2 2: x\nT-3 3: Y\n"}
    CHANGES = "N-2 (cambia), N-3 (desaparece), N-4 (nueva), T-3 (cambia)"

    def check_rules(self, others: str = "") -> tuple[str, str]:
        line = f"\r\n\r\n**Otras reglas:** {others}" if others else ""
        kind, problems = self.check("3. Otra", link=f"Part of EQ-3{line}")
        return kind, "\n".join(problems)

    def test_rules_and_their_spec_pass_together_and_are_named(self):
        for before in [{}, {"specs/3/spec.md": SPEC}]:
            with self.subTest(before):
                self.start_with(self.RULES | before)
                self.commit(self.NEW_RULES | {"specs/3/spec.md": SPEC + "\nNueva.\n"})
                self.assertEqual(self.check_rules(),
                                 (f"especificación y reglas de la issue 3: {self.CHANGES}", ""))

    def test_rules_are_compared_with_the_common_commit(self):
        self.start_with(self.RULES)
        self.commit(self.NEW_RULES | {"specs/3/spec.md": SPEC})
        self.git("checkout", "-q", "main")
        self.commit({"docs/normas.txt": self.RULES["docs/normas.txt"].replace("2: a", "2: A")})
        self.assertEqual(self.check_rules()[1], "")

    def test_rules_alone_wait_for_their_spec(self):
        for before in [{}, {"specs/3/spec.md": SPEC}]:
            with self.subTest(before):
                self.start_with(self.RULES | before)
                self.commit(self.NEW_RULES)
                kind, problems = self.check_rules()
                self.assertEqual(kind, f"reglas de la issue 3: {self.CHANGES}")
                self.assertRegex(problems, r"^falta la especificación: añade specs/3/spec\.md.*$")

    def test_only_the_rules_of_the_issue_can_change(self):
        self.start_with(self.RULES)
        rules = self.RULES["docs/normas.txt"]
        for before, after, line in [("N-1 2: a", "N-1 2: A", "+N-1 2: A"),
                                    ("N-1 2: a\n", "", "-N-1 2: a"),
                                    ("N-1 2: a", "N-1 3: a", "-N-1 2: a"),
                                    ("N-2 3: b", "N-2 2: b", "+N-2 2: b"),
                                    ("Normas", "Notas", "+Notas")]:
            for spec in [{}, {"specs/3/spec.md": SPEC}]:
                with self.subTest(after, spec=bool(spec)):
                    self.git("checkout", "-q", "-B", "pr", "main")
                    self.commit({"docs/normas.txt": rules.replace(before, after)} | spec)
                    self.assertIn(f"no «{line}»", self.check_rules()[1])

    def change_rules(self, *changes: tuple[str, str]) -> None:
        """La PR cambia las normas y añade la especificación de la issue 3."""
        self.git("checkout", "-q", "-B", "pr", "main")
        rules = self.RULES["docs/normas.txt"]
        for before, after in changes:
            self.assertIn(before, rules)
            rules = rules.replace(before, after)
        self.commit({"docs/normas.txt": rules, "specs/3/spec.md": SPEC})

    def test_the_text_of_named_rules_of_other_issues_can_change(self):
        self.start_with({"docs/normas.txt": self.RULES["docs/normas.txt"] + "N-5 4: e\n"})
        self.RULES = {"docs/normas.txt": self.RULES["docs/normas.txt"] + "N-5 4: e\n"}
        self.change_rules(("2: a", "2: A"), ("3: b", "3: B"), ("4: e", "4: E"))
        self.assertEqual(self.check_rules("N-1, N-5"), (
            "especificación y reglas de la issue 3: N-1 (cambia, de otra issue), N-2 (cambia), "
            "N-5 (cambia, de otra issue)", ""))
        problems = self.check_rules("N-1")[1]
        self.assertIn("no «+N-5 4: E»", problems)
        self.assertNotIn("N-1", problems)

    def test_named_rules_of_other_issues_change_only_their_text(self):
        self.start_with(self.RULES)
        for change, problem in [
                (("N-1 2: a\n", ""), "no «-N-1 2»"),
                (("N-1 2: a", "N-1 4: a"), "no «+N-1 4»"),
                (("Normas\nN-1 2: a\n", "N-1 2: a\nNormas\n"), "no «"),
                (("N-1 2: a", "N-1 2: ?"), "N-1 sin confirmar")]:
            with self.subTest(change):
                self.change_rules(change)
                self.assertIn(problem, self.check_rules("N-1")[1])
        self.change_rules(("N-3 3: c", "N-3 3: c\nN-9 2: z"))
        self.assertIn("no «+N-9 2»", self.check_rules("N-9")[1])

    def test_a_named_rule_that_does_not_change_fails(self):
        self.start_with(self.RULES)
        for changes, others in [([("3: b", "3: B")], "N-1"), ([("2: a", "2: A")], "N-1, N-8"), ([], "N-1")]:
            with self.subTest(others, changes=changes):
                self.change_rules(*changes)
                self.assertEqual(self.check_rules(others)[1],
                                 f"{others[-3:]} está en «Otras reglas» y no cambia")

    def test_a_draft_is_checked_without_a_pull_request(self):
        self.start_with(self.RULES)
        self.commit(self.NEW_RULES | {"specs/3/spec.md": SPEC})
        body = "**Issue:** 3. Otra\n\nPart of EQ-3\n"
        for text, branch, code, shown in [
                (body, "pr", 0, f"OK     borrador.md: especificación y reglas de la issue 3: {self.CHANGES}"),
                (body + "**Otras reglas:** N-1\n", "pr", 1, "N-1 está en «Otras reglas» y no cambia"),
                (body, "eq-3", 1, "en el nombre de la rama")]:
            with self.subTest(text, branch=branch):
                self.git("branch", "-q", "-m", branch)
                with open("borrador.md", "w", encoding="utf-8") as file:
                    file.write(text)
                output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
                with (contextlib.redirect_stdout(output),
                      mock.patch("sys.argv", ["check_pr.py", "borrador.md", "HEAD", "main"])):
                    self.assertEqual(check_pr.main(), code)
                output.seek(0)
                self.assertIn(shown, output.read())

    def test_rules_must_be_confirmed(self):
        self.start_with(self.RULES | {"docs/normas.txt": "N-2 3: ?\n"})
        # También si la que falta por confirmar no cambia en la PR.
        self.commit({"docs/tareas.txt": self.NEW_RULES["docs/tareas.txt"],
                     "specs/3/spec.md": SPEC})
        self.assertEqual(self.check_rules()[1], "N-2 sin confirmar")

    def test_spec_and_rules_with_any_other_file_fail(self):
        wider = SPEC.replace("- `codigo/suma.x` (nuevo)", "- `codigo/a.x`\n- `specs/3/spec.md`")
        for before in [{}, {"specs/3/spec.md": wider}]:
            for rules in [{}, self.NEW_RULES]:
                with self.subTest(amends=bool(before), rules=bool(rules)):
                    self.git("checkout", "-q", "-B", "main", self.first)
                    self.start_with(self.RULES | before)
                    self.commit(rules | {"specs/3/spec.md": wider + "\nNueva.\n", "codigo/a.x": ""})
                    self.assertIn("specs/3/spec.md va en una PR que, además, solo puede cambiar",
                                  self.check_rules()[1])

    def test_code_cannot_change_the_rules(self):
        wider = SPEC.replace("- `codigo/suma.x` (nuevo)", "- `codigo/suma.x`\n- `docs/normas.txt`")
        self.start_with(self.RULES | self.TESTS | {"specs/2/spec.md": wider})
        self.commit(self.CODE | {"docs/normas.txt": self.NEW_RULES["docs/normas.txt"]})
        self.assertEqual(self.problems(),
                         "docs/normas.txt tiene las reglas: una PR de código no las cambia")
        self.assertIn("docs/normas.txt tiene las reglas: quítalo",
                      "".join(check_pr.spec_problems(wider)))

    def test_rules_without_issue_are_decided_by_the_maintainer(self):
        self.start_with(self.RULES)
        self.commit(self.NEW_RULES)
        review = ExceptionTest.REVIEW | {"commit": {"oid": "pr"}}
        for extra in [{}, {"specs/3/spec.md": SPEC}]:
            with self.subTest(extra):
                self.commit(extra | {"docs/tareas.txt": f"{len(extra)}"})
                self.assertIn("@jefe", self.problems("ninguna", link=""))
                self.assertEqual(self.problems("ninguna", link="", reviews=(review,)), "")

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
