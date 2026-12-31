"""Tests de tools/rendimiento.py. Los ejecuta tools/check.py."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import check
import rendimiento


def game(frames: list[int] | None = None, samples: list[dict] | None = None,
         scores: int = rendimiento.MIN_SCORES, after: dict | None = None,
         reference: list[int] | None = None, missing: tuple[str, ...] = ()) -> dict:
    frames = frames or [10] * rendimiento.LONG_GAME
    return {"seed": 1, "frames": frames, "reference": reference or [20] * len(frames),
            "samples": samples or [{"nodos": 9}] * 8, "progress": list(range(1, scores + 1)),
            "after": after or {"nodos": 3}, "missing": missing}


def ramp(first: int, last: int) -> list[int]:
    half = rendimiento.LONG_GAME // 2
    return [first] * half + [last] * half


class PlayTest(unittest.TestCase):
    def test_accepts_a_real_game(self):
        self.assertEqual(rendimiento.play_problems([game(), game()]), [])

    def test_says_only_what_the_player_does_not_find(self):
        # La partida se ha quedado a medias: lo demás no dice nada.
        self.assertEqual(rendimiento.play_problems([game(), game([10], scores=0, missing=("un botón",))]),
                         ["semilla 1, fotograma 1: jugador.py busca un botón y no lo encuentra"])

    def test_rejects_a_game_with_few_scores(self):
        self.assertIn("solo sube 19 veces y se exigen 20", rendimiento.play_problems([game(scores=19)])[0])
        # Seguir con los mismos puntos no es puntuar.
        still = game() | {"progress": [1] * 50}
        self.assertIn("solo sube 1 veces", rendimiento.play_problems([still])[0])

    def test_rejects_any_short_game(self):
        short = game([10] * (rendimiento.LONG_GAME - 1))
        self.assertIn("dura 1199 fotogramas", rendimiento.play_problems([game(), short, game()])[0])

    def test_rejects_games_that_do_not_repeat(self):
        self.assertIn("RandomNumberGenerator", rendimiento.play_problems([game(), game(), game(scores=21)])[0])


class LeakTest(unittest.TestCase):
    def test_accepts_what_goes_up_and_down(self):
        samples = [{"nodos": count} for count in [9, 8, 9, 9, 9, 9, 9, 10]]
        self.assertEqual(rendimiento.leak_problems([game(samples=samples)]), [])

    def test_rejects_one_more_node(self):
        samples = [{"nodos": 9, "Coin": 5}] * 5 + [{"nodos": 10, "Coin": 6}] * 3
        self.assertEqual(rendimiento.leak_problems([game(samples=samples)]),
                         ["semilla 1: crece durante la partida: nodos: de 9 a 10; Coin: de 5 a 6"])

    def test_accepts_a_text_with_more_digits_but_not_one_that_grows(self):
        for last, fails in [(rendimiento.TEXT_MARGIN + 1, False), (rendimiento.TEXT_MARGIN + 2, True)]:
            samples = [{rendimiento.TEXT + "Main.t": count} for count in [1] * 4 + [last] * 4]
            with self.subTest(last=last):
                self.assertEqual(bool(rendimiento.leak_problems([game(samples=samples)])), fails)

    def test_rejects_one_more_object_after_the_first_game(self):
        games = [game(after={"objetos": count}) for count in (100, 100, 101)]
        self.assertIn("al volver al inicio: objetos: de 100 a 101; no se alcanza",
                      rendimiento.leak_problems(games)[0])

    def test_rejects_an_orphan_that_does_not_grow(self):
        samples = [{"huérfanos Coin": 1}] * 8
        self.assertIn("huérfanos Coin: 1", rendimiento.leak_problems([game(samples=samples)])[0])


class TimeTest(unittest.TestCase):
    def test_ignores_isolated_slow_frames(self):
        self.assertEqual(rendimiento.time_problems([game([10, 10, 900] * 400)]), [])

    def test_compares_with_the_reference(self):
        slow = [100] * rendimiento.LONG_GAME
        self.assertIn("5.0 veces", rendimiento.time_problems([game(slow)])[0])
        self.assertEqual(rendimiento.time_problems([game(slow, reference=[200] * len(slow))]), [])

    def test_rejects_an_end_slower_than_the_start(self):
        self.assertIn("2.0 veces lo que el principio", rendimiento.time_problems([game(ramp(10, 20))])[0])
        # Si se frena todo el equipo, no es el juego.
        self.assertEqual(rendimiento.time_problems([game(ramp(10, 20), reference=ramp(20, 40))]), [])

    def test_repeats_the_time_but_not_the_counts(self):
        slow = [game([100] * rendimiento.LONG_GAME)]
        leak = [game(samples=[{"nodos": count} for count in range(8)])]
        for played, plays, fails in [([slow, slow, [game()]], 3, False), ([slow] * 3, 3, True),
                                     ([leak], 1, True), ([[game(scores=0)]], 1, True),
                                     ([None], 1, True)]:
            with self.subTest(plays=plays, fails=fails), \
                    mock.patch.object(rendimiento, "play", side_effect=played) as play:
                self.assertEqual(bool(rendimiento.problems_in_game()), fails)
                self.assertEqual(play.call_count, plays)


class GodotTest(unittest.TestCase):
    """Con Godot de verdad y un juego mínimo, al que se le mete cada fallo."""

    SCENE = """[gd_scene format=3]
[ext_resource type="Script" path="res://{0}.gd" id="1"]
[node name="{0}" type="Node"]
script = ExtResource("1")
"""
    KEY = """
func _unhandled_key_input(event):
	if event.is_pressed(): get_tree().change_scene_to_file("res://{}.tscn")
"""
    GAME = """extends Node
var frames = 0
var kept = []
var text = ""
static var shared = []
func _physics_process(_delta):
	frames += 1
	"""
    PLAYER = """
const START = "la pantalla start"
const PLAYING = "la pantalla game"
const OVER = "el final"
var missing = []
func prepare(_root, _number): pass
func fix_seed(_node, _number): pass
func is_start(root): return root.has_node("start")
func is_playing(root): return root.has_node("game")
func is_over(root): return root.get_node("game").frames >= 1300
func progress(root): return root.get_node("game").frames
func play(_root): pass
func release(): pass
func advance_screen():
	var event = InputEventKey.new()
	event.keycode = KEY_ENTER
	event.pressed = true
	Input.parse_input_event(event)
"""

    def problems(self, code: str = "pass", player: str = PLAYER) -> tuple[str, str]:
        """Los avisos y lo que se muestra. code se ejecuta en cada fotograma."""
        with tempfile.TemporaryDirectory() as folder:
            for name, text in {
                    "project.godot": 'config_version=5\n[application]\nrun/main_scene="res://start.tscn"\n',
                    "start.tscn": self.SCENE.format("start"), "game.tscn": self.SCENE.format("game"),
                    "start.gd": "extends Node" + self.KEY.format("game"),
                    "game.gd": self.GAME + code + self.KEY.format("start")}.items():
                Path(folder, name).write_text(text, encoding="utf-8")
            with (mock.patch.object(check, "ROOT", Path(folder)),
                  mock.patch.object(rendimiento, "SEEDS", (1, 2)),
                  contextlib.redirect_stdout(io.StringIO()) as shown):
                return "\n".join(rendimiento.problems_in_game(player)), shown.getvalue()

    def test_accepts_a_game_without_faults(self):
        self.assertEqual(self.problems()[0], "")

    def test_says_what_grows(self):
        # Todo en las mismas partidas: abrir Godot es lo que más tarda.
        problems = self.problems("add_child(Timer.new()); kept.append(RefCounted.new()); text += \"x\"\n"
                                 "\tif frames == 1: Node2D.new()")[0]
        for expected in [r"sin liberar: huérfanos Node2D: \d+", r"partida: nodos: de \d+ a \d+; objetos: de",
                         r"; Timer: de \d+ a \d+", r"; RefCounted: de \d+ a \d+",
                         r"; elementos de game.gd.kept: de \d+ a \d+", r"; letras de game.gd.text: de \d+ a \d+"]:
            with self.subTest(expected):
                self.assertRegex(problems, expected)

    def test_says_what_stays_after_each_game(self):
        self.assertRegex(self.problems("if frames == 1: shared.append(RefCounted.new())")[0],
                         r"^semillas 1, 2: crece de una partida a otra, al volver al inicio: objetos: de")

    def test_measures_the_time(self):
        with mock.patch.object(rendimiento, "ATTEMPTS", 1):
            problems = self.problems("for i in 3 * frames: absf(i)")[0]
        self.assertIn("veces el bucle de referencia", problems)
        self.assertIn("veces lo que el principio", problems)

    def test_shows_the_last_counts_when_the_game_hangs(self):
        with mock.patch.object(rendimiento, "TIMEOUT", 3):
            problems, shown = self.problems("while frames > 700: pass")
        self.assertIn("no se han podido jugar", problems)
        self.assertRegex(shown, r"tiempo agotado \(3 s\)[^$]*Fotograma 600: .*nodos")

    def test_says_what_the_player_does_not_find(self):
        for old, new, expected in [
                ('has_node("start")', 'has_node("other")', "fotograma 0: jugador.py busca la pantalla start"),
                ('has_node("game")', 'has_node("other")', "fotograma 0: jugador.py busca la pantalla game"),
                (">= 1300", ">= 99999", "fotograma 6000: jugador.py busca el final"),
                ("play(_root): pass", 'play(_root): missing.append("una moneda")',
                 "fotograma 0: jugador.py busca una moneda")]:
            with self.subTest(expected):
                self.assertEqual(self.problems(player=self.PLAYER.replace(old, new))[0],
                                 f"semilla 1, {expected} y no lo encuentra")

    def test_fails_if_the_player_does_not_compile(self):
        with mock.patch.object(rendimiento, "MAX_FRAMES", 100):
            problems, shown = self.problems(player="func (")
        self.assertIn("no se han podido jugar", problems)
        self.assertNotIn("tiempo agotado", shown)


if __name__ == "__main__":
    unittest.main()
