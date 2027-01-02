"""Tests de tools/veredicto.py. Se copian con él: no usan nada del proyecto ni salen a internet."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_pr
import veredicto

SPEC = """
| C-1 | Suma 1 | R-05 | `test_a` |
| C-2 | Suma 2 | R-05 | `test_b` |
| C-3 | Suma 3 | R-05 | `test_c` |

## Riesgos y preguntas abiertas

1. **Un empate no suma.**
2. **Un nombre repetido vale una vez.**

Riesgo: ninguno.
"""
HEAD = "a" * 40
# Lo que cambia la PR, con su número de líneas en el commit. Ni el borrado ni la imagen tienen.
CHANGED = {"codigo/a.x": 12, "codigo/borrado.x": None, "codigo/imagen.png": None, "docs/reglas.md": 9,
           "specs/2/spec.md": 9}
ASSIGNMENT = """**Issue:** ninguna

## Encargo

| ID | Criterio |
|---|---|
| C-1 | Para lo que dice, con `\\| C-9 \\|` |
| C-2 | Lo dice la skill (sin test: es un texto) |

## Qué cambia

| C-8 | Otra tabla |
"""
# La PR solo cambia un control. Su archivo se llama como el que citan las respuestas de mantenibilidad.
CONTROLS = mock.patch.object(veredicto.tecnologia, "PROTECTED", ("codigo/", "tools/"))


def answer(names: str, cumple: str = "sí", detecta: str = "sí", extra: str = "") -> str:
    listed = ", ".join(f'"{name}"' for name in names.split())
    test = f'test_detecta = "{detecta}"\n' if "C-" in names else ""
    return (f"[[respuesta]]\nde = [{listed}]\ncumple = \"{cumple}\"\n{test}"
            f"prueba = '''Prueba de {names}.'''\n{extra}")


def quality(name: str, cumple: str = "sí", prueba: str = "Se lee bien: codigo/a.x:12.") -> str:
    return f"[[respuesta]]\nde = [\"{name}\"]\ncumple = \"{cumple}\"\nprueba = '''{prueba}'''\n"


def quality_except(*names: str) -> str:
    return "".join(quality(name) for name in veredicto.MAINTAINABILITY if name not in names)


def quality_block(names: str = '"M-3"', where: str = "codigo/a.x:3") -> str:
    return (f'[[bloqueo]]\nde = [{names}]\ndonde = "{where}"\n'
            'consecuencia = "Otra moneda pide dos cambios."\nalternativa = "Una sola función."\n')


def block(name: str, where: str = "codigo/a.x:3") -> str:
    return (f'[[bloqueo]]\nde = ["{name}"]\ndonde = "{where}"\nreproducir = "Paso 1.\\nPaso 2."\n'
            'esperado = "0"\nocurre = "5"\n')


class VerdictTest(unittest.TestCase):
    def run_tool(self, answers: str, *options: str, body: str = "**Issue:** 2. Puntos",
                 head: str = HEAD) -> str:
        """Devuelve lo que muestra o el motivo por el que se niega. Guarda lo que se publica."""
        self.published = []

        def gh(*arguments: str) -> str:
            if arguments[:2] == ("pr", "view"):
                return json.dumps({"body": body, "headRefOid": head,
                                   "files": [{"path": path} for path in CHANGED]})
            self.published.append((arguments[:4], Path(arguments[4]).read_text(encoding="utf-8")))
            return "https://ejemplo/1\n"

        def git(*arguments: str) -> str:
            if arguments[0] == "grep":
                self.assertEqual(arguments[-1], HEAD)
                return "".join(f"{HEAD}:{path}\0{count}\n"
                               for path, count in (CHANGED | {"codigo/ajeno.x": 9}).items() if count)
            if arguments[0] == "diff":
                self.assertEqual(arguments[1:],
                                 ("--name-only", "--no-renames", "-z", f"origin/main...{HEAD}"))
                return "".join(f"{path}\0" for path in CHANGED)
            self.assertEqual(arguments, ("show", "origin/main:specs/2/spec.md"))
            return SPEC

        output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "respuestas.toml")
            file.write_text(answers, encoding="utf-8")
            with (mock.patch.object(veredicto, "gh", gh), mock.patch.object(check_pr, "git", git),
                  mock.patch("sys.argv", ["veredicto.py", "7", HEAD, str(file), *options]),
                  contextlib.redirect_stdout(output)):
                try:
                    veredicto.main()
                except SystemExit as error:
                    return str(error)
        output.seek(0)
        return output.read()

    def show(self, *answers: str, rest: str | None = None, **options: str) -> str:
        """Con la mantenibilidad cumplida, si no se indica otra."""
        rest = quality_except() if rest is None else rest
        return self.run_tool("".join(answers) + rest, "--mostrar", **options)

    def assert_verdict(self, expected: str, shown: str) -> None:
        self.assertEqual(shown.split("\n")[0], f"**/verificar: {expected}** · commit {HEAD}")

    def test_verdict_comes_from_the_answers(self):
        criteria, notes = answer("C-1 C-2 C-3"), answer("I-1 I-2")
        for expected, answers in [
                ("SIN BLOQUEOS", [criteria, notes]),
                ("SIN BLOQUEOS", ['observaciones = ["Una", "Dos"]\n', criteria, notes]),
                ("CON BLOQUEOS", [criteria, answer("I-1"), answer("I-2", "no"), block("I-2")]),
                ("CON BLOQUEOS", [answer("C-1 C-2"), answer("C-3", detecta="no"), notes, block("C-3")]),
                ("CON BLOQUEOS", [criteria, notes, block("R-05")]),
                ("CON BLOQUEOS", [answer("C-1 C-2 C-3", "sin comprobar"), notes, block("R-05")]),
                ("INCOMPLETA", [criteria, answer("I-1 I-2", "sin comprobar")]),
                ("INCOMPLETA", [answer("C-1 C-2 C-3", detecta="sin comprobar"), notes])]:
            with self.subTest(answers):
                self.assert_verdict(expected, self.show(*answers))

    def test_every_identifier_needs_one_answer(self):
        self.assertIn("falta la respuesta de I-2", self.show(answer("C-1 C-2 C-3 I-1")))
        shown = self.show(answer("C-1 C-2 C-3 I-1 I-2 I-3"), answer("C-1"))
        self.assertIn("sobra I-3", shown)
        self.assertIn("C-1 tiene varias respuestas", shown)

    def test_a_no_and_its_block_go_together(self):
        rest = answer("C-1 C-2 I-1 I-2")
        self.assertIn("falta el bloqueo de C-3", self.show(rest, answer("C-3", "no")))
        self.assertIn("falta el bloqueo de C-3", self.show(rest, answer("C-3", detecta="no")))
        self.assertIn("hay un bloqueo de C-3", self.show(rest, answer("C-3"), block("C-3")))

    def test_rejects_an_incomplete_form(self):
        rest = answer("C-1 C-2 C-3 I-1 I-2")
        for problem, answers in [
                ("sobra «veredicto»", 'veredicto = "SIN BLOQUEOS"\n' + rest),
                ("3 textos como máximo", 'observaciones = ["1", "2", "3", "4"]\n' + rest),
                ("«test_detecta» falta", rest.replace('test_detecta = "sí"\n', "")),
                ("«prueba» falta", answer("C-1").replace("Prueba de C-1.", " ")),
                ("«cumple» es", answer("C-1", "casi")),
                ("«donde» es archivo:línea", rest + block("R-05", "codigo/a.x")),
                ("no se puede leer", "de = [")]:
            with self.subTest(problem):
                self.assertIn(problem, self.show(answers))
        for answers in [answer("C-1").replace("[[respuesta]]", "[respuesta]"), "respuesta = 1"]:
            with self.subTest(answers):
                self.assertIn("con dos corchetes", self.show(answers, rest=""))
        for field in ("de", "donde", "reproducir", "esperado", "ocurre"):
            with self.subTest(field):
                without = "".join(line for line in block("R-05").splitlines(keepends=True)
                                  if not line.startswith(field))
                self.assertIn(f"«{field}» falta", self.show(rest, without))

    def test_report_groups_what_is_met(self):
        self.assertEqual(self.show(
            'observaciones = ["Una"]\n', answer("C-3 C-1 C-2 I-1"), answer("I-2", "no"), block("I-2")),
            f"""**/verificar: CON BLOQUEOS** · commit {HEAD}

**Bloquean:**

- `codigo/a.x:3` (I-2)
  - **Cómo reproducirlo:** Paso 1.
    Paso 2.
  - **Se esperaba:** 0
  - **Ocurre:** 5

**Criterios:** se cumplen 3 de 3 criterios y 1 de 2 interpretaciones (I-N).

- **C-1 a C-3, I-1:** Prueba de C-3 C-1 C-2 I-1.
- **I-2, no se cumple:** Prueba de I-2.

**Mantenibilidad:** se cumplen M-1 nombres (`codigo/a.x:12`), M-2 sitio (`codigo/a.x:12`), \
M-3 abstracción (`codigo/a.x:12`), M-4 nada de sobra (`codigo/a.x:12`), M-5 crecimiento (`codigo/a.x:12`).

**Observaciones:**

- Una

Este informe no vale para commits posteriores.
""")

    def test_report_says_what_was_not_checked(self):
        shown = self.show(answer("C-1 C-2", detecta="sin comprobar"), answer("C-3", "sin comprobar"),
                          answer("I-1 I-2"))
        pending = shown.partition("**Sin comprobar:**")[2]
        self.assertIn("detecta la rotura: C-1, C-2.", pending)
        self.assertIn("- **C-3:** Prueba de C-3.", pending)

    def test_fast_track_declares_its_criterion(self):
        body = "**Issue:** ninguna"
        self.assertIn("«criterio» falta", self.show(answer("C-1"), body=body))
        named = answer("C-1", extra='criterio = "`test_a` espera 0"\n')
        shown = self.show(named, body=body)
        self.assert_verdict("SIN BLOQUEOS", shown)
        self.assertIn("**C-1, `test_a` espera 0:** Prueba de C-1.", shown)
        self.assertIn("sobra «criterio»", self.show(named))

    def test_an_assignment_needs_an_answer_for_each_criterion(self):
        for body in [ASSIGNMENT, ASSIGNMENT.replace("\n", "\r\n"), ASSIGNMENT.partition("\n## Qué")[0]]:
            with self.subTest(body):
                self.assert_verdict("SIN BLOQUEOS", self.show(answer("C-1 C-2"), body=body))
                shown = self.show(answer("C-1"), body=body)
                self.assertIn("falta la respuesta de C-2", shown)
                self.assertNotIn("C-8", shown)
        self.assertIn("sobra «criterio»",
                      self.show(answer("C-1 C-2", extra='criterio = "x"\n'), body=ASSIGNMENT))

    def test_the_assignment_does_not_count_with_an_issue(self):
        # Ni siquiera si está mal escrito.
        for body in [ASSIGNMENT, "**Issue:** ninguna\n\n## Encargo\n"]:
            body = body.replace("ninguna", "2. Puntos")
            self.assertIn("falta la respuesta de C-3", self.show(answer("C-1 C-2 I-1 I-2"), body=body))
            self.assert_verdict("SIN BLOQUEOS", self.show(answer("C-1 C-2 C-3 I-1 I-2"), body=body))

    def test_refuses_an_assignment_with_unseen_or_repeated_criteria(self):
        second = "| C-2 | Lo dice la skill |"
        first = "| C-1 | Para"
        for problem, body in [
                ("no hay criterios", "**Issue:** ninguna\n\n## Encargo"),
                ("no hay criterios", "**Issue:** ninguna\n\n## Encargo\n\n- C-1: algo\n\n## Qué cambia\n"),
                ("esta línea no es un criterio, «| C-N | … |»: | **C-2** |",
                 ASSIGNMENT.replace("| C-2 |", "| **C-2** |")),
                ("esta línea no es un criterio, «| C-N | … |»: |C-2|",
                 ASSIGNMENT.replace("| C-2 |", "|C-2|")),
                ("esta línea no es un criterio, «| C-N | … |»: | Uno | Para",
                 ASSIGNMENT.replace(first, "| Uno | Para")),
                ("C-1 está repetido", ASSIGNMENT.replace("| C-2 |", "| C-1 |")),
                ("C-2 está repetido", ASSIGNMENT + f"\n## Encargo\n\n{second}\n")]:
            with self.subTest(body):
                self.assertIn(f"«## Encargo»: {problem}", self.show(answer("C-1 C-2"), body=body))

    def test_refuses_an_unseen_criterion_among_valid_ones(self):
        rest = "\n## Qué cambia"
        for line in ("- C-6: algo", "* **C-6** algo", "1. C-6 algo", "- C6 algo", "- [ ] C-6: algo", "### C-6",
                     "> C-6: algo", "C-6 | algo |", "**C-6** | algo |", "C6 | algo |", "| | C-6 | algo |",
                     "C-6: algo", "**C-6:** algo", "C-6. Algo", "C-6 — algo"):
            # Pegada a la tabla y en su propio párrafo.
            for before in ("", "\n"):
                for end in ("\n", "\r\n"):
                    body = ASSIGNMENT.replace(rest, f"{before}{line}\n{rest}").replace("\n", end)
                    with self.subTest(body):
                        self.assertIn(f"«## Encargo»: esta línea no es un criterio, «| C-N | … |»: {line}",
                                      self.show(answer("C-1 C-2"), body=body))
        # También en el sitio de la cabecera.
        body = ASSIGNMENT.replace("| ID | Criterio |", "| **C-6** | algo |")
        self.assertIn("«| C-N | … |»: | **C-6** | algo |", self.show(answer("C-1 C-2"), body=body))

    def test_an_assignment_can_mention_other_criteria(self):
        text = ("\nSon los de antes y uno más, C-6: los de la tabla, de C-4 a\nC-9. El último cambia\n"
                "C-6: ya no vale. Lo demás, como en\nC-7 y C-8.\n\nC-4 y C-5 no cambian.\n")
        for body in [ASSIGNMENT.replace("\n## Qué", f"{text}\n## Qué"),
                     ASSIGNMENT.replace("| ID |", f"{text}\n| ID |"),
                     ASSIGNMENT.replace("Lo dice la skill", "Como `- C-6: …` o C-7 \\| algo")]:
            with self.subTest(body):
                self.assert_verdict("SIN BLOQUEOS", self.show(answer("C-1 C-2"), body=body))

    def test_only_an_assignment_admits_a_criterion_without_test(self):
        answers = answer("C-1") + answer("C-2", detecta="no aplica")
        with CONTROLS:
            shown = self.show(answers, body=ASSIGNMENT)
        self.assert_verdict("SIN BLOQUEOS", shown)
        self.assertIn("- **C-2, sin test:** Prueba de C-2.", shown)
        for body in ("**Issue:** 2. Puntos", "**Issue:** ninguna"):
            self.assertIn("«test_detecta» es «sí», «no», «sin comprobar»", self.show(answers, body=body))

    def test_a_criterion_goes_without_test_only_if_its_row_says_why(self):
        mark = "(sin test: es un texto)"
        answers = answer("C-1") + answer("C-2", detecta="no aplica")
        for end, accepted in [
                (mark, True), ("(sin test: es un texto (una skill))", True),
                ("(sin test: )", False), ("(sin test:)", False), ("(sin test)", False), ("", False),
                (f"{mark} y algo más", False), (f"{mark} y algo (más)", False), (f"`{mark}`", False),
                (f"{mark} | otra", False)]:
            with self.subTest(end), CONTROLS:
                shown = self.show(answers, body=ASSIGNMENT.replace(mark, end))
                if accepted:
                    self.assert_verdict("SIN BLOQUEOS", shown)
                else:
                    self.assertIn("C-2: «no aplica» no vale en «test_detecta», porque su fila", shown)
        with CONTROLS:
            # La marca de una fila no vale para otra, aunque se responda por las dos a la vez.
            shown = self.show(answer("C-1 C-2", detecta="no aplica"), body=ASSIGNMENT)
        self.assertIn("C-1: «no aplica» no vale en «test_detecta», porque su fila", shown)
        self.assertNotIn("C-2:", shown)

    def test_no_criterion_goes_without_test_if_the_product_changes(self):
        answers = answer("C-1") + answer("C-2", detecta="no aplica")
        for file, accepted in [("logic/a.x", False), ("tests/unit/a.x", False), ("tools/b.py", True),
                               ("docs/reglas.md", True), ("README.md", True), ("specs/2/spec.md", True)]:
            with self.subTest(file), CONTROLS, mock.patch.dict(CHANGED, {file: 3}):
                shown = self.show(answers, body=ASSIGNMENT)
                if accepted:
                    self.assert_verdict("SIN BLOQUEOS", shown)
                else:
                    self.assertIn("C-2: «no aplica» no vale en «test_detecta», porque la PR cambia el "
                                  f"producto ({file})", shown)
                    self.assert_verdict("SIN BLOQUEOS", self.show(answer("C-1 C-2"), body=ASSIGNMENT))

    def test_every_maintainability_criterion_needs_its_own_answer(self):
        fast = answer("C-1", extra='criterio = "`test_a` espera 0"\n')
        for body, rest in [("**Issue:** 2. Puntos", answer("C-1 C-2 C-3 I-1 I-2")),
                           ("**Issue:** ninguna", fast)]:
            for name in veredicto.MAINTAINABILITY:
                with self.subTest(name, body=body):
                    self.assertIn(f"falta la respuesta de {name}",
                                  self.show(rest, rest=quality_except(name), body=body))
            together = quality("M-1").replace('"M-1"', '"M-1", "M-2"')
            self.assertIn("cada M-N va solo",
                          self.show(rest, together, rest=quality_except("M-1", "M-2"), body=body))
        self.assertIn("«cumple» es «sí», «no», «no aplica»",
                      self.show(rest, quality("M-1", "sin comprobar"), rest=quality_except("M-1")))
        self.assertIn("«cumple» es", self.show(answer("C-1", "no aplica")))

    def test_maintainability_cites_a_line_of_the_changed_code(self):
        rest = answer("C-1 C-2 C-3 I-1 I-2")
        for cited, accepted in [
                ("codigo/a.x:1", True), ("codigo/a.x:12", True), ("`codigo/a.x:3-5`", True),
                ("como codigo/ajeno.x:2, en codigo/a.x:3", True),
                ("todo bien", False), ("codigo/a.x", False), ("codigo/a.x:0", False),
                ("codigo/a.x:13", False), ("a.x:3", False), ("otro/codigo/a.x:3", False),
                ("codigo/ajeno.x:2", False), ("codigo/borrado.x:1", False), ("docs/reglas.md:1", False),
                ("specs/2/spec.md:1", False)]:
            with self.subTest(cited):
                shown = self.show(rest, quality("M-2", prueba=cited), rest=quality_except("M-2"))
                self.assertEqual("M-2: «prueba» no cita" not in shown, accepted, shown)
                if accepted:
                    self.assert_verdict("SIN BLOQUEOS", shown)
        failed = rest + quality("M-3", "no", "todo mal") + quality_block()
        self.assertIn("M-3: «prueba» no cita", self.show(failed, rest=quality_except("M-3")))

    def test_a_control_or_an_instruction_can_be_cited(self):
        rest = answer("C-1 C-2 C-3 I-1 I-2")
        for file in ("tools/a.py", ".github/workflows/a.yml", ".claude/skills/a/SKILL.md", "AGENTS.md"):
            with self.subTest(file), mock.patch.dict(CHANGED, {file: 3}):
                self.assert_verdict("SIN BLOQUEOS", self.show(
                    rest, quality("M-2", prueba=f"{file}:3"), rest=quality_except("M-2")))

    def test_not_applicable_is_refused_with_code_to_cite(self):
        rest = answer("C-1 C-2 C-3 I-1 I-2")
        for reason in ("no toca", "No toca codigo/a.x:3."):
            with self.subTest(reason):
                shown = self.show(rest, quality("M-5", "no aplica", reason), rest=quality_except("M-5"))
                self.assertIn("M-5: «no aplica» no vale", shown)
                self.assertIn("responde «sí» o «no» y cita", shown)

    def test_not_applicable_without_code_to_cite_needs_only_its_reason(self):
        rest = answer("C-1 C-2 C-3 I-1 I-2")
        # Quedan un borrado, una imagen, un documento y una especificación.
        with mock.patch.dict(CHANGED, {"codigo/a.x": None}):
            shown = self.show(rest, rest="".join(
                quality(name, "no aplica", "Solo borra.") for name in veredicto.MAINTAINABILITY))
            self.assert_verdict("SIN BLOQUEOS", shown)
            self.assertIn("- **M-5 crecimiento, no aplica:** Solo borra.", shown)
            self.assertIn("«prueba» falta", self.show(rest, quality("M-5", "no aplica", " ")))

    def test_a_maintainability_no_blocks_with_its_harm(self):
        failed = answer("C-1 C-2 C-3 I-1 I-2") + quality("M-3", "no", "Copia: codigo/a.x:3.")
        rest = quality_except("M-3")
        shown = self.show(failed, quality_block(), rest=rest)
        self.assert_verdict("CON BLOQUEOS", shown)
        self.assertIn("""- `codigo/a.x:3` (M-3)
  - **Consecuencia:** Otra moneda pide dos cambios.
  - **Alternativa:** Una sola función.
""", shown)
        self.assertIn("- **M-3 abstracción, no se cumple:** Copia: codigo/a.x:3.", shown)
        self.assertIn("falta el bloqueo de M-3", self.show(failed, rest=rest))
        self.assertIn("hay un bloqueo de M-3", self.show(answer("C-1 C-2 C-3 I-1 I-2"), quality_block()))
        self.assertIn("«consecuencia» falta", self.show(failed, block("M-3"), rest=rest))
        for field in ("consecuencia", "alternativa"):
            without = "".join(line for line in quality_block().splitlines(keepends=True)
                              if not line.startswith(field))
            with self.subTest(field):
                self.assertIn(f"«{field}» falta", self.show(failed, without, rest=rest))
        for where in ("codigo/ajeno.x:2", "codigo/a.x:13", "en codigo/a.x:3"):
            with self.subTest(where):
                self.assertIn("«donde» no es una línea",
                              self.show(failed, quality_block(where=where), rest=rest))
        self.assertIn("cada M-N va solo", self.show(failed, quality_block('"M-3", "C-1"'), rest=rest))

    def test_help_explains_every_maintainability_criterion(self):
        with mock.patch.object(veredicto.tecnologia, "MAINTAINABILITY", {"M-2": "Lo propio."}):
            shown = veredicto.criteria_help()
        for name in veredicto.MAINTAINABILITY:
            self.assertIn(f"{name}, ", shown)
        self.assertIn("Lo propio.", shown)

    def test_publishes_only_the_verified_commit(self):
        answers = answer("C-1 C-2 C-3 I-1 I-2") + quality_except()
        shown = self.show(answers, rest="")
        self.assertEqual(self.published, [])
        self.assertIn("https://ejemplo/1", self.run_tool(answers))
        self.assertEqual(self.published, [(("pr", "comment", "7", "--body-file"), shown)])
        self.assertIn("b" * 40, self.run_tool(answers, head="b" * 40))
        self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
