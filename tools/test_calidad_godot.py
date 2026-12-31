"""Con Godot de verdad: la lista de avisos de calidad.py es la suya y convierte cada uno en error."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import calidad
import check

EXCLUDED = {"inferred_declaration", "return_value_discarded", "unsafe_call_argument"}
NOT_WARNINGS = {"enable", "directory_rules", "renamed_in_godot_4_hint"}
SCRIPT = """extends SceneTree


func _init() -> void:
	for property: Dictionary in ProjectSettings.get_property_list():
		var name: String = property["name"]
		if name.begins_with("debug/gdscript/warnings/"):
			print("aviso ", name.get_file(), "=", ProjectSettings.get_setting(name))
	for path: String in ["res://logic/a.gd", "res://tests/a.gd", "res://addons/a.gd"]:
		var script: GDScript = load(path)
		print(path, " ", script != null and script.can_instantiate())
	quit()
"""


class GodotTest(unittest.TestCase):
    def test_godot_has_these_warnings_and_makes_them_errors(self):
        with tempfile.TemporaryDirectory() as folder, check.temporary_user_data() as env:
            project = Path(folder)
            unused = "extends RefCounted\n\n\nfunc a() -> void:\n\tvar b: int = 1\n"
            settings = (check.ROOT / "project.godot").read_text(encoding="utf-8")
            warnings = "\n".join(line for line in settings.splitlines() if line.startswith("gdscript/"))
            for path, text in {"project.godot": f"config_version=5\n[debug]\n{warnings}\n", "a.gd": SCRIPT,
                               "logic/a.gd": unused, "tests/a.gd": unused, "addons/a.gd": unused}.items():
                (project / path).parent.mkdir(exist_ok=True)
                (project / path).write_text(text, encoding="utf-8")
            output = subprocess.run(
                [check.find_godot(), "--headless", "--path", folder, "-s", "res://a.gd"], env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=60).stdout
        found = dict(line.removeprefix("aviso ").split("=", 1)
                     for line in output.splitlines() if line.startswith("aviso "))
        self.assertEqual(found.keys() - NOT_WARNINGS, calidad.WARNINGS | EXCLUDED, output)
        self.assertEqual({name for name in calidad.WARNINGS if found[name] != "2"}, set())
        for path, loads in [("logic", "false"), ("tests", "false"), ("addons", "true")]:
            self.assertIn(f"res://{path}/a.gd {loads}", output)


if __name__ == "__main__":
    unittest.main()
