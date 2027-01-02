"""Tests de tools/revision.py. Se copian con él: no usan nada del proyecto ni salen a internet."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check_pr
import revision
import veredicto

HEAD = "a" * 40
# Una regla es una línea «nombre issue».
FILES = {"docs/normas.txt": "R-01 2\nR-02 2\nR-03 3\nR-04 2\nR-10 2\n", "docs/tareas.txt": "fila 2\n",
         "specs/2/spec.md": "x\n" * 12}


def criterion(name: str, cumple: str = "sí") -> str:
    return f"[[respuesta]]\nde = [\"{name}\"]\ncumple = \"{cumple}\"\nprueba = '''Prueba de {name}.'''\n"


def criteria(**states: str) -> str:
    """Los cinco se cumplen, salvo los que se indican como E1="no"."""
    return "".join(criterion(name, states.get(name.replace("-", ""), "sí")) for name in revision.CRITERIA)


def rules(names: str = "R-01 R-02 R-04 R-10", record: str = "no depende de sensaciones") -> str:
    listed = ", ".join(f'"{name}"' for name in names.split())
    return f"[[respuesta]]\nde = [{listed}]\nconstancia = \"{record}\"\nprueba = '''Motivo de {names}.'''\n"


def block(names: str = '"E-2"', where: str = "specs/2/spec.md:12") -> str:
    return (f'[[bloqueo]]\nde = [{names}]\ndonde = "{where}"\nconsecuencia = "Sumaría 3."\n'
            'correccion = "Poner 2."\n')


class ReviewTest(unittest.TestCase):
    def setUp(self):
        for name, value in [("RULE_FILES", ["docs/normas.txt", "docs/tareas.txt"]),
                            ("rules_in", self.rules_in)]:
            patch = mock.patch.object(revision.tecnologia, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    @staticmethod
    def rules_in(path: str, source: str, issue: str) -> tuple[list[str], dict[str, str], list[str]]:
        rows = re.findall(rf"^(\S+) {issue}$", source, re.MULTILINE)
        return [], dict.fromkeys(rows, ""), []

    def run_tool(self, answers: str, *options: str, head: str = HEAD,
                 files: tuple[str, ...] = ("docs/normas.txt", "specs/2/spec.md")) -> str:
        """Devuelve lo que muestra o el motivo por el que se niega. Guarda lo que se publica."""
        self.published = []

        def gh(*arguments: str) -> str:
            if arguments[:2] == ("pr", "view"):
                return json.dumps({"body": "**Issue:** ninguna", "headRefOid": head,
                                   "files": [{"path": path} for path in files]})
            self.published.append((arguments[:4], Path(arguments[4]).read_text(encoding="utf-8")))
            return "https://ejemplo/1\n"

        def git(*arguments: str) -> str:
            if arguments[0] == "grep":
                self.assertEqual(arguments[-1], HEAD)
                return "".join(f"{HEAD}:{path}\0{text.count(chr(10))}\n" for path, text in FILES.items())
            commit, _, path = arguments[1].partition(":")
            self.assertEqual((arguments[0], commit), ("show", HEAD))
            return FILES[path]

        output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "respuestas.toml")
            file.write_text(answers, encoding="utf-8")
            with (mock.patch.object(veredicto, "gh", gh), mock.patch.object(check_pr, "git", git),
                  mock.patch("sys.argv", ["revision.py", "7", HEAD, str(file), *options]),
                  contextlib.redirect_stdout(output)):
                try:
                    revision.main()
                except SystemExit as error:
                    return str(error)
        output.seek(0)
        return output.read()

    def show(self, *answers: str, **options: object) -> str:
        return self.run_tool("".join(answers), "--mostrar", **options)

    def test_verdict_comes_from_the_answers(self):
        for expected, answers in [
                ("SIN BLOQUEOS", [criteria(), rules()]),
                ("SIN BLOQUEOS", ['observaciones = ["Una"]\n', criteria(), rules("R-01", "probada"),
                                  rules("R-02 R-04", "renuncia"), rules("R-10")]),
                ("CON BLOQUEOS", [criteria(E2="no"), rules(), block()]),
                ("CON BLOQUEOS", [criteria(), rules("R-01 R-02 R-04"), rules("R-10", "sin probar")]),
                ("CON BLOQUEOS", [criteria(E1="sin comprobar"), rules(record="sin probar")]),
                ("INCOMPLETA", [criteria(E1="sin comprobar"), rules()])]:
            with self.subTest(answers):
                self.assertEqual(self.show(*answers).split("\n")[0],
                                 f"**/revisar: {expected}** · commit {HEAD}")

    def test_every_criterion_and_rule_of_the_issue_needs_one_answer(self):
        for name in revision.CRITERIA:
            with self.subTest(name):
                self.assertIn(f"falta la respuesta de {name}",
                              self.show(criteria().replace(criterion(name), ""), rules()))
        self.assertIn("falta la respuesta de R-10", self.show(criteria(), rules("R-01 R-02 R-04")))
        shown = self.show(criteria(), criterion("E-1"), criterion("E-6"), rules(), rules("R-01 R-03"))
        for problem in ["E-1 tiene varias respuestas", "sobra E-6", "R-01 tiene varias respuestas",
                        "sobra R-03"]:
            with self.subTest(problem):
                self.assertIn(problem, shown)
        # Las reglas de cada especificación que cambia la PR.
        self.assertIn("falta la respuesta de R-03", self.show(
            criteria(), rules(), files=("specs/2/spec.md", "specs/3/spec.md")))

    def test_a_no_and_its_block_go_together(self):
        self.assertIn("falta el bloqueo de E-2", self.show(criteria(E2="no"), rules()))
        self.assertIn("hay un bloqueo de E-2", self.show(criteria(), rules(), block()))

    def test_a_block_cites_a_line_of_the_commit(self):
        for where, problem in [("specs/2/spec.md:13", "no es una línea"), ("otro.x:1", "no es una línea"),
                               ("en specs/2/spec.md:1", "no es una línea"),
                               ("specs/2/spec.md", "«donde» es archivo:línea")]:
            with self.subTest(where):
                self.assertIn(problem, self.show(criteria(E2="no"), rules(), block(where=where)))

    def test_rejects_an_incomplete_form(self):
        failed = criteria(E2="no") + rules()
        for problem, answers in [
                ("3 textos como máximo", 'observaciones = ["1", "2", "3", "4"]\n' + criteria()),
                ("«cumple» es «sí», «no», «sin comprobar»", criteria(E1="no aplica")),
                ("«constancia» es «no depende", rules(record="confirmada")),
                ("«constancia» falta", rules().replace("constancia", "cumple")),
                ("cada E-N va solo", criteria().replace('"E-1"', '"E-1", "E-2"')),
                ("cada E-N va solo", failed + block('"E-2", "E-3"')),
                ("«de» es «E-1», «E-2»", failed + block('"R-01"'))]:
            with self.subTest(problem):
                self.assertIn(problem, self.show(answers))
        for field in ("de", "donde", "consecuencia", "correccion"):
            without = "".join(line for line in block().splitlines(keepends=True)
                              if not line.startswith(field))
            with self.subTest(field):
                self.assertIn(f"«{field}» falta", self.show(failed, without))
        for field, answers in [("prueba", criterion("E-1")), ("prueba", rules())]:
            with self.subTest(answers):
                self.assertIn("«prueba» falta", self.show(re.sub("'''.+'''", "' '", answers)))

    def test_report_puts_blocks_first_and_groups_the_rest(self):
        self.assertEqual(self.show(
            'observaciones = ["Una"]\n', criteria(E2="no", E3="sin comprobar"), block(),
            rules("R-04 R-02 R-01"), rules("R-10", "sin probar")),
            f"""**/revisar: CON BLOQUEOS** · commit {HEAD}

**Bloquean:**

- `specs/2/spec.md:12` (E-2 valores)
  - **Qué pasaría:** Sumaría 3.
  - **Cómo corregirlo:** Poner 2.
- **R-10, sin probar:** Motivo de R-10.
  - **Cómo corregirlo:** que el mantenedor la pruebe o renuncie expresamente a probarla, y que conste en \
la PR.

**Criterios:** se cumplen 3 de 5.

- **E-1 reglas:** Prueba de E-1.
- **E-2 valores, no se cumple:** Prueba de E-2.
- **E-4 diseño:** Prueba de E-4.
- **E-5 suposiciones:** Prueba de E-5.

**Reglas:**

- **R-01, R-02, R-04, no depende de sensaciones:** Motivo de R-04 R-02 R-01.

**Observaciones:**

- Una

**Sin comprobar:**

- **E-3 pruebas:** Prueba de E-3.

Este informe no vale para commits posteriores.
""")

    def test_publishes_only_the_last_commit_of_a_spec(self):
        answers = criteria() + rules()
        shown = self.show(answers)
        self.assertEqual(self.published, [])
        self.assertIn("SIN BLOQUEOS https://ejemplo/1", self.run_tool(answers))
        self.assertEqual(self.published, [(("pr", "comment", "7", "--body-file"), shown)])
        for reason, options in [("b" * 40, {"head": "b" * 40}),
                                ("no cambia ningún specs", {"files": ("specs/_plantilla.md", "a.x")})]:
            with self.subTest(reason):
                self.assertIn(reason, self.run_tool(answers, **options))
                self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
