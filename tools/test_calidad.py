"""Tests de tools/calidad.py: por cada regla, lo que la incumple y algo parecido que la cumple."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import calidad

SETTINGS = ('run/main_scene="res://scenes/a.tscn"\n[debug]\n\n'
            + "".join(f"gdscript/warnings/{name}=2\n" for name in sorted(calidad.WARNINGS)))
SCENE = '[gd_scene format=3]\n[ext_resource type="Script" path="res://scenes/a.gd" id="1"]\n'
START = "extends Node2D\n\n\n"


class RuleCase(unittest.TestCase):
    """Un juego mínimo que cumple todo: una escena con un script."""

    def problems(self, code: str = START, known: dict | None = None, **changes) -> str:
        files = {"project.godot": SETTINGS, "scenes/a.tscn": SCENE, "scenes/a.gd": code}
        return "\n".join(calidad.problems_in(files | changes.get("files", {}), known or {}))

    def check(self, expected: str, bad: list[str], good: list[str], start: str = START) -> None:
        for code in bad:
            with self.subTest(incumple=code):
                self.assertIn(expected, self.problems(start + code))
        for code in good:
            with self.subTest(cumple=code):
                self.assertEqual(self.problems(start + code), "")

    def check_body(self, expected: str, bad: list[str], good: list[str], name: str = "_ready") -> None:
        """El código va dentro de una función."""
        header = START + f"func {name}() -> void:\n\t"
        self.check(expected, *([line.replace("\n", "\n\t") + "\n" for line in lines] for lines in (bad, good)),
                   start=header)


class LimitsTest(RuleCase):
    def function(self, body: str, arguments: str = "") -> str:
        return START + f"func _ready({arguments}) -> void:\n{body}"

    def check_limit(self, name: str, limit: int, code) -> None:
        self.assertEqual(calidad.LIMITS[name][0], limit)
        self.assertEqual(self.problems(code(limit)), "")
        self.assertIn(f"{name}: {limit + 1}, máximo {limit}: {calidad.LIMITS[name][1]}",
                      self.problems(code(limit + 1)))

    def test_complexity(self):
        self.check_limit("complejidad", 7, lambda n: self.function("\tif a:\n\t\tpass\n" * (n - 1)))

    def test_every_condition_counts_for_complexity(self):
        # Cada una llega al límite, y con un if más lo supera.
        for body in ["\ta = b" + " and b or b" * 3, "\ta = b" + " && b || b" * 3,
                     "\ta = " + "1 if b else " * 6 + "2",
                     "\ta = func() -> bool: return b" + " and b" * 6,
                     "\ta = func() -> void:\n" + "\t\tif b:\n\t\t\tpass\n" * 6,
                     "\tif a:\n\t\tpass\n" + "\telif b:\n\t\tpass\n" * 5 + "\telse:\n\t\tpass",
                     "\twhile a:\n\t\tpass\n" * 2 + "\tfor i in 2:\n\t\tpass\n" * 2
                     + "\tfor i: int in 2:\n\t\tpass\n" * 2,
                     "\tmatch a:\n" + "".join(f"\t\t{i}:\n\t\t\tpass\n" for i in range(6)) + "\t\t_:\n\t\t\tpass",
                     "\tmatch a:\n" + "\t\t1 when b:\n\t\t\tpass\n" * 3 + "\t\tvar c:\n\t\t\tpass",
                     # Ni un texto ni el nombre de un nodo son condiciones.
                     "\ta = b" + " and b" * 6 + '\n\ta = ["if", "or", $A/if/and]']:
            with self.subTest(body):
                self.assertEqual(self.problems(self.function(body + "\n")), "")
                self.assertIn("complejidad: 8, máximo 7",
                              self.problems(self.function(body + "\n\tif a:\n\t\tpass\n")))

    def test_set_and_get_have_the_limits_of_a_function(self):
        for header, name in [("set(value)", "a.set"), ("get", "a.get"), ("get()", "a.get")]:
            def code(body: str) -> str:
                return START + f"var a: int:\n\t{header}:\n{body}"
            with self.subTest(header):
                self.check_limit("complejidad", 7, lambda n: code("\t\tif b:\n\t\t\tpass\n" * (n - 1)))
                self.check_limit("líneas de código", 20, lambda n: code("\t\tshow()\n" * n))
                self.check_limit("anidamiento", 3, lambda n: code(
                    "".join("\t" * (i + 1) + "for i: int in 2:\n" for i in range(1, n))
                    + "\t" * (n + 1) + "show()\n"))
                self.assertIn(f"scenes/a.gd:5: {name}(): líneas", self.problems(code("\t\tshow()\n" * 21)))

    def test_lines_without_comments_nor_blanks(self):
        self.check_limit("líneas de código", 20, lambda n: self.function(
            "\t# Nota\n\n" + "\tshow()\n" * n + "\n\t# Nota\n\n\nfunc _draw() -> void:\n\tshow()\n"))

    def test_nesting(self):
        self.check_limit("anidamiento", 3, lambda n: self.function(
            "".join("\t" * i + "for i: int in 2:\n" for i in range(1, n)) + "\t" * n + "show()\n"))

    def test_arguments(self):
        self.check_limit("argumentos", 5, lambda n: self.function(
            "\tpass\n", ", ".join(f"a{i}: int" for i in range(n)) + ","))

    def test_file_lines(self):
        self.check_limit("líneas del archivo", 150, lambda n: START + "# Nota\n" * (n - 3))

    def test_used_classes(self):
        def problems(count: int) -> str:
            names = [f"C{i}" for i in range(count)]
            files = {f"logic/{name}.gd": f"class_name {name}\n" for name in names}
            return self.problems(START + "".join(f"var a{name}: Array[{name}]\n" for name in names)
                                 + '# C99\nvar text: String = "C99"\n', files=files)
        self.assertEqual(problems(10), "")
        self.assertIn("scenes/a.gd: clases usadas: 11, máximo 10", problems(11))

    def test_repeated_block_in_the_same_file_or_in_another(self):
        limit = calidad.LIMITS["fichas seguidas repetidas"][0]
        self.assertEqual(limit, 50)
        for count in (limit, limit + 1):
            # 7 fichas de «var a: Array = []» y un número con muchos signos. Lo de alrededor cambia.
            same = f"\tvar a: Array = [{'- ' * (count - 8)}1]\n"
            one = f"func _ready() -> void:\n\tb = 1\n{same}\tshow()\n"
            other = f"func _draw() -> void:\n\tb = 2\n{same}\thide()\n"
            for shown in (self.problems(START + one + other),
                          self.problems(START + one, files={"tests/test_b.gd": START + "# Nota\n" + other})):
                self.assertEqual("fichas seguidas repetidas: 51, máximo 50" in shown, count > limit, shown)


class KnownTest(RuleCase):
    """La lista de lo que ya superaba un límite solo mengua."""
    KEY = ("argumentos", "scenes/a.gd _ready")

    def with_arguments(self, count: int, known: int) -> str:
        arguments = ", ".join(f"a{i}: int" for i in range(count))
        return self.problems(START + f"func _ready({arguments}) -> void:\n\tpass\n", {self.KEY: known})

    def test_it_cannot_get_worse_and_must_follow_improvements(self):
        self.assertEqual(self.with_arguments(7, 7), "")
        self.assertIn("argumentos: 8, máximo 7", self.with_arguments(8, 7))
        self.assertIn("6, antes 7: ha mejorado; baja su valor", self.with_arguments(6, 7))
        self.assertIn("quítalo de KNOWN", self.with_arguments(5, 7))

    def test_the_game_has_nothing_pending(self):
        self.assertEqual([place for _, place in calidad.KNOWN if not place.startswith("tests/")], [])


class SettingsTest(RuleCase):
    def test_every_warning_is_an_error(self):
        line = "gdscript/warnings/unused_variable=2\n"
        self.assertEqual(self.problems(), "")
        for change in ["", line.replace("2", "1"), line + "gdscript/warnings/enable=false\n",
                       line + 'gdscript/warnings/directory_rules={"res://scenes": 0}\n',
                       line + "gdscript/warnings/unused_variable.editor=0\n"]:
            with self.subTest(change):
                self.assertIn("gdscript/warnings/", self.problems(
                    files={"project.godot": SETTINGS.replace(line, change)}))

    def test_errors_by_default_can_be_missing_but_not_off(self):
        for name in calidad.ERRORS_BY_DEFAULT:
            line = f"gdscript/warnings/{name}=2\n"
            self.assertEqual(self.problems(files={"project.godot": SETTINGS.replace(line, "")}), "")
            self.assertIn("sobra", self.problems(files={
                "project.godot": SETTINGS.replace(line, line.replace("2", "1"))}))

    def test_autoload(self):
        section = "\n[autoload]\n\n"
        self.assertEqual(self.problems(files={"project.godot": SETTINGS + section + "[display]\n"}), "")
        self.assertIn("autoload", self.problems(files={
            "project.godot": SETTINGS + section + 'Game="*res://scenes/a.gd"\n'}))

    def test_hidden_configuration(self):
        for name in calidad.HIDDEN_CONFIG:
            with self.subTest(name):
                self.assertIn(f"{name}: cambia", self.problems(files={name: ""}))


class BansTest(RuleCase):
    def test_silenced_warnings(self):
        self.check("apaga un aviso", ['@warning_ignore("x")\nvar a: int\n', '@warning_ignore_start("x")\n'],
                   ["@export var a: int\n", '# @warning_ignore("x")\n', 'var a: String = "@warning_ignore"\n'])
        self.check("apaga gdlint o gdformat", ["# gdlint: ignore=max-returns\n", "# gdformat: off\n"],
                   ["# Lo mira gdlint\n", 'var a: String = "# gdlint: off"\n'])

    def test_commented_code(self):
        self.check("código comentado", ["# var a: int = 1\n", "# a = 1\n", "#a.b(1)\n", "# if a:\n",
                                        "# func a() -> void:\n", "# return a\n", "# await a\n"],
                   ["# Suma 1 a la cuenta\n", "# Nota (rara)\n", "# Nota\n", "## a = 1\n",
                    "# Ver get_rect().\n", "var a: int = 1  # a = 1\n", 'var a: String = """\n# a = 1\n"""\n'])

    def test_debug_prints(self):
        self.check_body("resto de depuración", ["print(1)", "print_debug(1)"],
                        ["a.print(1)", "# Usa print\nshow()", 'a("print(1)")'])

    def test_calls_by_text(self):
        self.check_body("nombre en un texto",
                        ['call("a")', 'a.call_deferred(&"b", 1)', 'connect("a", b)', "Callable(self, 'a')",
                         'get_tree().call_group("a", "b")'],
                        ["a.call(1)", 'a.call("Hola a todos")', "b.call_deferred()", "a.connect(b)",
                         'a.set_deferred("b", 1)', 'c.get("a")'])

    def test_a_scene_does_not_know_what_is_outside(self):
        self.check_body("sale de su escena",
                        ["get_parent().hide()", "a.get_parent()", '$"../B".hide()', 'get_node("..")',
                         'get_node("/root/A")', "owner.hide()", "get_tree().root.hide()",
                         "get_tree().current_scene.hide()"],
                        ["$A/B.hide()", 'a("Espera...")', 'a("/rooting")', "a.root.hide()",
                         "get_tree().quit()", "# owner\nshow()", 'a("../b.png")'])
        self.check("sale de su escena", [], ["func _init(owner: String) -> void:\n\ta(owner)\n"])

    def test_static_variables(self):
        self.check("estado global", ["static var a: int = 1\n"], ["var a: int = 1\n", "const A: int = 1\n"])

    def test_loading_during_the_game(self):
        self.check("constante", ['var a: Resource = load("res://a.png")\n',
                                 'var a: Resource = preload("res://a.png")\n',
                                 "func _ready() -> void:\n\tResourceLoader.load(a)\n"],
                   ['const A: Texture2D = preload("res://a.png")\n', "func _ready() -> void:\n\tconfig.load(a)\n"])

    def test_script_inside_a_scene(self):
        inside = SCENE + '[sub_resource type="{}" id="2"]\n'
        self.assertIn("a.tscn:3: script dentro", self.problems(files={"scenes/a.tscn": inside.format("GDScript")}))
        self.assertEqual(self.problems(files={"scenes/a.tscn": inside.format("CircleShape2D")}), "")


class FrameTest(RuleCase):
    def test_expensive_work(self):
        self.check_body("en cada fotograma",
                        ["$A.hide()", "%A.hide()", 'get_node("A").hide()', "if a:\n\t$A.hide()",
                         "A.new()", "for i: int in 2:\n\tA.instantiate()", "add_child(a)",
                         "if A.new():\n\tpass", 'FileAccess.open("a", 1)'],
                        ["a.hide()", "if a:\n\tA.new()", "match a:\n\t1:\n\t\tA.new()", "A.create()",
                         "a = func() -> void: A.new()"], name="_physics_process")
        self.check_body("en cada fotograma", ["$A.hide()"], [], name="_process")
        self.check_body("en cada fotograma", [], ["$A.hide()"], name="_ready")

    def test_follows_the_functions_of_the_file(self):
        other = "\n\nfunc b() -> void:\n\tc()\n\n\nfunc c() -> void:\n\tA.new()\n\tb()\n"
        self.check("a.gd:13: crea", ["func _process(_d: float) -> void:\n\tb()\n" + other,
                                     "func _process(_d: float) -> void:\n\tself.b()\n" + other],
                   ["func _process(_d: float) -> void:\n\tif a:\n\t\tb()\n" + other,
                    "func _ready() -> void:\n\tb()\n" + other])


class FoldersTest(RuleCase):
    def test_everything_is_in_a_checked_folder(self):
        for name in ["systems/b.gd", "b.gd", "systems/scenes/b.tscn", "b.tres"]:
            content = START if name.endswith(".gd") else "[gd_scene format=3]\n"
            for path, wrong in [(name, True), (f"scenes/{name}", False)]:
                with self.subTest(path):
                    shown = self.problems(START + f'const P: String = "res://{path}"\n', files={path: content})
                    self.assertEqual(f"{path}: fuera de logic, scenes, tests" in shown, wrong, shown)
                    self.assertEqual(shown == "", not wrong)

    def test_it_reads_every_folder_except_addons(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for name in ["project.godot", "systems/ñ.gd", ".oculta/b.tres", "b.tscn", "scenes/a.gd",
                         "scenes/a.gd.uid", "scenes/addons/a.gd", "addons/a.gd", "build/a.gd", "a.png"]:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text("", encoding="utf-8")
            (root / ".gitignore").write_text("build/\n", encoding="utf-8")
            self.assertEqual(set(calidad.read_files(root)), {
                "project.godot", "systems/ñ.gd", ".oculta/b.tres", "b.tscn", "scenes/a.gd",
                "scenes/a.gd.uid", "scenes/addons/a.gd"})


class RelationsTest(RuleCase):
    def test_cycles(self):
        logic = "class_name B\n{}\n"
        for path, content, main in [
            ("logic/b.gd", logic.format("var a: A"), "var b: B\n"),
            ("logic/b.gd", logic.format('const A: Script = preload("res://scenes/a.gd")'), "var b: B\n"),
            ("logic/b.gd", 'extends "../scenes/a.gd"\n', 'const B: Script = preload("res://logic/b.gd")\n'),
            ("scenes/a.tscn", SCENE, 'const B: PackedScene = preload("a.tscn")\n'),
        ]:
            with self.subTest(content=content, main=main):
                self.assertIn("dependencia en círculo", self.problems(
                    "class_name A\n" + START + main, files={path: content}))
        # Cambiar de una escena a otra por su ruta no hace que una necesite a la otra.
        self.assertEqual(self.problems(START + 'const MENU: String = "res://scenes/a.tscn"\nvar b: B\n',
                                       files={"logic/b.gd": logic.format("# A")}), "")

    def test_unused_files(self):
        for name, content in [("logic/b.gd", "class_name B\n"), ("scenes/b.tscn", "[gd_scene format=3]\n")]:
            with self.subTest(name):
                self.assertIn(f"{name}: no se usa", self.problems(START + "# B\n", files={name: content}))
                self.assertEqual(self.problems(START + f'const P: String = "res://{name}"\n',
                                               files={name: content}), "")

    def test_files_named_by_uid(self):
        files = {"scenes/a.gd.uid": "uid://script\n",
                 "scenes/a.tscn": SCENE.replace("format=3", 'format=3 uid="uid://scene"')
                                       .replace("res://scenes/a.gd", "uid://script"),
                 "project.godot": SETTINGS.replace("res://scenes/a.tscn", "uid://scene")}
        self.assertEqual(self.problems(files=files), "")

    def test_unused_functions(self):
        used = "func a() -> void:\n\tpass\n"
        self.check("nadie llama a a()", [used, used + "# a()\n", used + 'var b: String = "a"\n'],
                   [used + "\n\nfunc _ready() -> void:\n\ta()\n"])
        self.assertEqual(self.problems(START + used, files={
            "scenes/a.tscn": SCENE + '[connection signal="pressed" from="A" to="." method="a"]\n'}), "")
        self.assertEqual(self.problems(START + used, files={
            "tests/test_a.gd": START + "func test_a() -> void:\n\ta()\n"}), "")
        self.assertIn("nadie llama a b()", self.problems(files={
            "tests/test_a.gd": START + "func b() -> void:\n\tpass\n"}))


class TestsOfTheGameTest(RuleCase):
    def test_what_applies_to_a_test(self):
        header = START + "func test_a() -> void:\n\t"
        for body in ["get_parent()", 'load("res://a.png")', "# Nota\n" * 200]:
            self.assertEqual(self.problems(files={"tests/test_a.gd": header + "pass\n\t" + body + "\n"}), "")
        for body in ["print(1)", "show()\n\t# a = 1", "show()\n\t" * 21]:
            self.assertIn("tests/test_a.gd:", self.problems(files={"tests/test_a.gd": header + body + "\n"}))


class MainTest(RuleCase):
    def test_a_script_that_cannot_be_read(self):
        for code in ["func a(\n", "func a() -> void:\n\t# Nada\n", "var a: int:\n\tget():\n\t\t# Nada\n"]:
            self.assertIn("scenes/a.gd: gdtoolkit no puede analizarlo", self.problems(code))

    def test_the_repository_passes(self):
        files = calidad.read_files(Path(calidad.ROOT))
        self.assertIn("scenes/main.gd", files)
        self.assertEqual(calidad.problems_in(files, calidad.KNOWN), [])


if __name__ == "__main__":
    unittest.main()
