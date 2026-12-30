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


def answer(names: str, cumple: str = "sí", detecta: str = "sí", extra: str = "") -> str:
    listed = ", ".join(f'"{name}"' for name in names.split())
    test = f'test_detecta = "{detecta}"\n' if "C-" in names else ""
    return (f"[[respuesta]]\nde = [{listed}]\ncumple = \"{cumple}\"\n{test}"
            f"prueba = '''Prueba de {names}.'''\n{extra}")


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
                return json.dumps({"body": body, "headRefOid": head})
            self.published.append((arguments[:4], Path(arguments[4]).read_text(encoding="utf-8")))
            return "https://ejemplo/1\n"

        def git(*arguments: str) -> str:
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

    def show(self, *answers: str, **options: str) -> str:
        return self.run_tool("".join(answers), "--mostrar", **options)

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
                ("con dos corchetes", rest.replace("[[respuesta]]", "[respuesta]")),
                ("con dos corchetes", "respuesta = 1"),
                ("«donde» es archivo:línea", rest + block("R-05", "codigo/a.x")),
                ("no se puede leer", "de = [")]:
            with self.subTest(problem):
                self.assertIn(problem, self.show(answers))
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

    def test_publishes_only_the_verified_commit(self):
        answers = answer("C-1 C-2 C-3 I-1 I-2")
        shown = self.show(answers)
        self.assertEqual(self.published, [])
        self.assertIn("https://ejemplo/1", self.run_tool(answers))
        self.assertEqual(self.published, [(("pr", "comment", "7", "--body-file"), shown)])
        self.assertIn("b" * 40, self.run_tool(answers, head="b" * 40))
        self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
