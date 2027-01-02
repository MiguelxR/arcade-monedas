"""Tests de tools/verificado.py. Se copian con él: no usan nada del proyecto ni salen a internet."""

import contextlib
import io
import json
import subprocess
import unittest
from unittest import mock

import revision
import veredicto
import verificado

HEAD, OLD = "a" * 40, "b" * 40
APP = "revisor[bot]"


def comment(verdict: str = "SIN BLOQUEOS", commit: str = HEAD, skill: str = "verificar",
            **changes: object) -> dict:
    return {"user": {"login": APP}, "created_at": "2026-01-01T10:00:00Z",
            "updated_at": "2026-01-01T10:00:00Z",
            "body": f"**/{skill}: {verdict}** · commit {commit}\n\nSin hallazgos.\n"} | changes


def review(verdict: str = "SIN BLOQUEOS", **changes: object) -> dict:
    return comment(verdict, skill="revisar", **changes)


class VerifiedTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(verificado.tecnologia, "VERIFIER", "revisor")
        patch.start()
        self.addCleanup(patch.stop)

    def run_tool(self, files: list[str | dict], comments: list[dict], commit: str = HEAD,
                 base: str = "main", missing: int = 0) -> tuple[int, str]:
        """Código de salida y lo que escribe, con las listas de la API en páginas de dos."""
        files = [{"filename": file} if isinstance(file, str) else file for file in files]
        pull = {"head": {"sha": HEAD}, "changed_files": len(files) + missing,
                "base": {"ref": base, "repo": {"default_branch": "main"}}}

        def gh(*arguments: str) -> str:
            self.assertEqual(arguments[0], "api")
            path = arguments[-1].partition("?")[0]
            if path.endswith("/pulls/7"):
                return json.dumps(pull)
            self.assertEqual(arguments[1:3], ("--paginate", "--slurp"))
            items = {"files": files, "comments": comments}[path.rpartition("/")[2]]
            return json.dumps([items[start:start + 2] for start in range(0, len(items), 2)])

        output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with (mock.patch.object(verificado, "gh", gh), contextlib.redirect_stdout(output),
              mock.patch("sys.argv", ["verificado.py", "7", commit])):
            code = verificado.main()
        output.seek(0)
        return code, output.read()

    def assert_result(self, code: int, reason: str, *arguments: object, **options: object) -> None:
        found, shown = self.run_tool(*arguments, **options)
        self.assertEqual(found, code, shown)
        self.assertIn(reason, shown)
        self.assertEqual(shown.count("\n"), 1)
        self.assertLessEqual(len(shown.strip()), 140)

    def assert_invalid(self, **changes: object) -> None:
        self.assert_result(1, "no hay informe", ["a.x"], [comment(**changes)])
        self.assert_result(1, "no hay informe", [self.SPEC], [review(**changes)])

    SPEC = "specs/7/spec.md"

    def test_only_documents_need_no_report(self):
        self.assert_result(0, "Solo cambia documentos", ["docs/reglas.md", "docs/a/b.x", "README.md"], [])

    def test_a_spec_needs_a_clean_review_of_the_last_commit(self):
        for files in [[self.SPEC], ["docs/reglas.md", self.SPEC],
                      [{"filename": "docs/a.md", "previous_filename": self.SPEC}]]:
            for comments, reason in [
                    ([], "una especificación y no hay informe de la App: ejecuta /revisar 7"),
                    ([review(commit=OLD)], "otro commit, bbbbbbb: ejecuta /revisar 7"),
                    ([review("CON BLOQUEOS")], "CON BLOQUEOS"),
                    ([review("INCOMPLETA")], "INCOMPLETA"),
                    ([review(), review("CON BLOQUEOS")], "CON BLOQUEOS"),
                    ([review("CON BLOQUEOS"), review()], "")]:
                with self.subTest(files=files, comments=comments):
                    self.assert_result(int(bool(reason)), reason, files, comments)

    def test_a_report_never_counts_as_the_other(self):
        self.assert_result(1, "ejecuta /revisar 7", [self.SPEC], [comment()])
        self.assert_result(1, "ejecuta /verificar 7", ["a.x"], [review()])
        # Tampoco tapa uno anterior del otro tipo.
        self.assert_result(1, "CON BLOQUEOS", [self.SPEC], [review("CON BLOQUEOS"), comment()])
        self.assert_result(0, "no tiene bloqueos", [self.SPEC], [review(), comment("CON BLOQUEOS")])

    def test_code_and_spec_need_both_reports(self):
        files = ["a.x", self.SPEC]
        self.assert_result(1, "ejecuta /revisar 7", files, [comment()])
        self.assert_result(1, "ejecuta /verificar 7", files, [review()])
        for comments in [[comment(), review()], [review(), comment()]]:
            self.assert_result(0, "/revisar y el de /verificar", files, comments)

    def test_any_other_file_needs_to_be_verified(self):
        for file in ["codigo/a.x", "nuevo", "codigo/docs/a.md", "codigo/README.md", "README.md.x", "docs.x",
                     "Docs/a.md", "tools/a.py", ".github/workflows/a.yml", ".claude/skills/a/SKILL.md",
                     "AGENTS.md", "specs/_plantilla.md", "specs/7/notas.md"]:
            with self.subTest(file):
                files = ["docs/a.md", "docs/b.md", file]
                self.assert_result(1, "no hay informe de la App: ejecuta /verificar 7", files, [])
                self.assert_result(1, "otro commit", files, [comment(commit=OLD)])
                self.assert_result(0, "no tiene bloqueos", files, [comment()])

    def test_a_moved_file_counts_in_both_paths(self):
        for new, old in [("docs/a.x", "codigo/a.x"), ("codigo/a.x", "docs/a.x")]:
            with self.subTest(new):
                self.assert_result(1, "no hay informe", [
                    {"filename": new, "previous_filename": old}], [])

    def test_code_with_a_clean_report_passes(self):
        self.assert_result(0, "no tiene bloqueos", ["a.x"], [comment()])

    def test_blocked_or_incomplete_report_fails(self):
        for verdict in ("CON BLOQUEOS", "INCOMPLETA"):
            with self.subTest(verdict):
                self.assert_result(1, verdict, ["a.x"], [comment(verdict)])

    def test_the_last_valid_report_decides(self):
        blocked, person = comment("CON BLOQUEOS"), {"user": {"login": "alguien"}}
        self.assert_result(1, "CON BLOQUEOS", ["a.x"], [comment(), comment(), blocked])
        self.assert_result(0, "no tiene bloqueos", ["a.x"], [blocked, blocked, comment()])
        self.assert_result(1, "CON BLOQUEOS", ["a.x"], [blocked, comment(**person)])

    def test_code_without_report_fails(self):
        self.assert_result(1, "no hay informe", ["a.x"], [])

    def test_report_of_another_commit_fails(self):
        self.assert_result(1, "otro commit", ["a.x"], [comment(commit=OLD)])

    def test_only_the_last_commit_passes(self):
        self.assert_result(1, "ya no es el último", ["docs/a.md"], [], commit=OLD)
        self.assert_result(1, "ya no es el último", ["a.x"], [comment(commit=OLD)], commit=OLD)

    def test_another_base_fails(self):
        self.assert_result(1, "no va contra main", ["docs/a.md"], [], base="otra")

    def test_only_the_app_publishes_reports(self):
        # Sin corchetes puede ser una persona. Una cuenta borrada llega sin usuario.
        for user in [{"login": "revisor"}, {"login": "alguien"}, {"login": "otra[bot]"}, None]:
            with self.subTest(user):
                self.assert_invalid(user=user)

    def test_an_edited_report_is_not_valid(self):
        self.assert_invalid(updated_at="2026-01-01T10:00:01Z")

    def test_the_first_line_is_exact(self):
        line = f"**/verificar: SIN BLOQUEOS** · commit {HEAD}"
        self.assert_result(0, "no tiene bloqueos", ["a.x"], [comment(body=line)])
        for body in [None, "", f"\n{line}", f"> {line}", f"{line} ", f"{line}\r\n", f"x\n{line}",
                     line.replace("SIN", "Sin"), line.replace("SIN BLOQUEOS", "APROBADA")]:
            with self.subTest(body):
                self.assert_invalid(body=body)

    def test_the_report_cites_the_full_commit(self):
        for commit in [HEAD[:7], HEAD[:39], HEAD.upper(), "z" * 40]:
            with self.subTest(commit):
                self.assert_invalid(commit=commit)

    def test_reads_the_line_that_veredicto_writes(self):
        data = {"respuesta": [{"de": ["C-1"], "cumple": "sí", "test_detecta": "sí", "prueba": "x"}]}
        text = veredicto.report(data, ["C-1"], HEAD, {})
        self.assert_result(0, "no tiene bloqueos", ["a.x"], [comment(body=text)])
        text = revision.report({"respuesta": [{"de": ["E-1"], "cumple": "sí", "prueba": "x"}]}, HEAD)
        self.assert_result(0, "no tiene bloqueos", [self.SPEC], [comment(body=text)])

    def test_an_incomplete_list_of_files_is_an_error(self):
        with self.assertRaisesRegex(SystemExit, "1 de los 2 archivos"):
            self.run_tool(["docs/a.md"], [], missing=1)

    def test_a_failure_of_the_api_is_an_error(self):
        # Aunque gh haya escrito una parte antes de fallar.
        failed = subprocess.CompletedProcess([], 1, stdout="[[]]")
        with (mock.patch.object(veredicto.subprocess, "run", return_value=failed),
              mock.patch("sys.argv", ["verificado.py", "7", HEAD]),
              contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")),
              self.assertRaisesRegex(SystemExit, "FALLA  gh api")):
            verificado.main()


if __name__ == "__main__":
    unittest.main()
