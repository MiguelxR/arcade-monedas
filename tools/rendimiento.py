"""Juega partidas largas con Godot y falla si algo crece o tarda demasiado. Lo ejecuta check.py.

Uso: python tools/rendimiento.py

Cómo se juega está en jugador.py; lo de aquí sirve para otro proyecto. El récord real no se toca.
"""

import json
import sys
import tempfile
from pathlib import Path
from statistics import median

import check
import jugador
from capturar import UNTYPED

# Una partida por semilla. La última repite la primera: deben salir iguales.
SEEDS = (1, 2, 3, 1)
# Fotogramas que debe durar una partida para comparar su principio con su final: 20 segundos.
LONG_GAME = 1200
# Si no ha acabado tras estos fotogramas, algo se ha quedado esperando. Las cuatro ocupan 14.500.
MAX_FRAMES = 60000
TIMEOUT = 30
# Veces que se mide el tiempo antes de fallar: otro programa puede ocupar el equipo un momento.
ATTEMPTS = 3
# Máximo de un fotograma, en bucles de referencia de 200 llamadas.
MAX_COST = 1.2
# Máximo del último cuarto de una partida respecto al primero.
MAX_SLOWDOWN = 1.5

SCRIPT = "extends SceneTree\n" + UNTYPED + """
var player
var current_seed = 0

func _initialize():
	var arguments = OS.get_cmdline_user_args()
	player = load(arguments[0]).new()
	node_added.connect(func(node): player.fix_seed(node, current_seed))
	change_scene_to_file(ProjectSettings.get_setting("application/run/main_scene"))
	var games = []
	for number in arguments.slice(2):
		current_seed = int(number)
		games.append(await _play())
	FileAccess.open(arguments[1], FileAccess.WRITE).store_string(JSON.stringify(games))
	print("Partidas terminadas")
	quit()

func _play():
	print("Semilla ", current_seed, ": esperando la pantalla de inicio")
	while not player.is_start(current_scene):
		await process_frame
	print("Esperando a que empiece")
	player.advance_screen()
	while not player.is_playing(current_scene):
		await process_frame
	print("Jugando")
	var scene = current_scene
	var frames = []
	var reference = []
	var samples = []
	var progress = []
	while player.is_playing(scene):
		if frames.size() % 60 == 59:
			samples.append(_count())
			progress.append(player.progress(scene))
			# Si el juego se cuelga, es lo que se verá.
			if frames.size() % 600 == 599:
				print("Fotograma ", frames.size() + 1, ": ", samples[-1])
		player.play(scene)
		reference.append(_time_reference())
		# Hasta que se reanuda pasa un fotograma entero del juego, sin nada de este script.
		var start = Time.get_ticks_usec()
		await process_frame
		frames.append(Time.get_ticks_usec() - start)
	player.release()
	progress.append(player.progress(scene))
	print("Esperando a volver al inicio")
	player.advance_screen()
	while not player.is_start(current_scene):
		await process_frame
	# Lo que se libera al cambiar de escena desaparece en el fotograma siguiente.
	await process_frame
	await process_frame
	return {seed = current_seed, progress = progress, frames = frames, reference = reference,
		samples = samples, after = _count()}

func _time_reference():
	var start = Time.get_ticks_usec()
	var total = 0
	for i in 200:
		total = _add_one(total)
	return Time.get_ticks_usec() - start

func _add_one(value):
	return value + 1

## Cuántos nodos y objetos hay; de qué tipo son los que se alcanzan desde la escena, y cuánto miden
## las listas de sus variables. Godot no permite recorrer los demás objetos.
func _count():
	var found = {
		"nodos": Performance.get_monitor(Performance.OBJECT_NODE_COUNT),
		"objetos": Performance.get_monitor(Performance.OBJECT_COUNT),
	}
	for id in Node.get_orphan_node_ids():
		_add(found, "huérfanos " + _type(instance_from_id(id)), 1)
	var pending = [root]
	var seen = {}
	while pending:
		var value = pending.pop_back()
		if value is Array:
			pending.append_array(value)
		elif value is Dictionary:
			pending.append_array(value.keys() + value.values())
		elif typeof(value) == TYPE_OBJECT and is_instance_valid(value) and not seen.has(value):
			seen[value] = true
			_add(found, _type(value), 1)
			if value is Node:
				pending.append_array(value.get_children(true))
			for property in value.get_property_list():
				if property.usage & PROPERTY_USAGE_SCRIPT_VARIABLE:
					var content = value.get(property.name)
					pending.append(content)
					if typeof(content) >= TYPE_DICTIONARY:
						_add(found, "elementos de %s.%s" % [_type(value), property.name], content.size())
	return found

func _add(found, name, amount):
	found[name] = found.get(name, 0) + amount

func _type(object):
	var script = object.get_script()
	if script == null:
		return object.get_class()
	# El nombre es un StringName, que se escribiría con «&».
	var name = str(script.get_global_name())
	return name if name else script.resource_path.get_file()
"""


def growth(before: list[dict], after: list[dict]) -> list[str]:
    """Lo que siempre vale más después que antes: así no cuenta lo que solo sube y baja."""
    names = sorted({name for sample in after for name in sample})
    # Lo general, primero; después, de qué tipo es.
    names.sort(key=lambda name: name not in ("nodos", "objetos"))
    found = []
    for name in names:
        low = max(sample.get(name, 0) for sample in before)
        high = min(sample.get(name, 0) for sample in after)
        if high > low:
            found.append(f"{name}: de {low:.0f} a {high:.0f}")
    if found and all(text.startswith(("nodos:", "objetos:")) for text in found):
        found.append("no se alcanza desde la escena: no se sabe de qué tipo es")
    return found


def quarters(values: list) -> tuple[list, list]:
    size = len(values) // 4
    return values[:size], values[-size:]


def long_games(games: list[dict]) -> list[dict]:
    return [game for game in games if len(game["frames"]) >= LONG_GAME]


def seeds_of(games: list[dict]) -> str:
    return f"semillas {', '.join(str(game['seed']) for game in games)}"


def play_problems(games: list[dict]) -> list[str]:
    """Si no ha jugado de verdad, lo demás no mide nada."""
    problems = [f"semilla {game['seed']}: la partida acaba sin conseguir nada: revisa jugador.py"
                for game in games if game["progress"][-1] <= 0]
    if games[0]["progress"] != games[-1]["progress"]:
        problems.append(f"semilla {games[0]['seed']}: dos partidas iguales acaban distinto: "
                        "fix_seed(), en jugador.py, no fija todo el azar")
    if not long_games(games):
        longest = max((len(game["frames"]) for game in games))
        problems.append(f"ninguna partida llega a {LONG_GAME} fotogramas; la más larga, {longest}: "
                        "revisa jugador.py")
    return problems


def leak_problems(games: list[dict]) -> list[str]:
    problems = []
    for game in games:
        orphans = {name: count for sample in [*game["samples"], game["after"]]
                   for name, count in sample.items() if name.startswith("huérfanos ")}
        if orphans:
            shown = ", ".join(f"{name}: {count:.0f}" for name, count in orphans.items())
            problems.append(f"semilla {game['seed']}: nodos fuera de la escena sin liberar: {shown}")
            break
    for game in long_games(games):
        if found := growth(*quarters(game["samples"])):
            problems.append(f"semilla {game['seed']}: crece durante la partida: {'; '.join(found)}")
            break
    # La primera partida carga recursos que se quedan: se compara desde que termina.
    if found := growth([games[0]["after"]], [games[-1]["after"]]):
        problems.append(f"{seeds_of(games)}: crece de una partida a otra, al volver al inicio: "
                        f"{'; '.join(found)}")
    return problems


def time_problems(games: list[dict]) -> list[str]:
    """La mediana no cuenta los fotogramas sueltos en que otro programa ocupa el equipo."""
    frame = median(time for game in games for time in game["frames"])
    reference = median(time for game in games for time in game["reference"])
    problems = []
    if frame > MAX_COST * reference:
        problems.append(f"{seeds_of(games)}: un fotograma tarda {frame:.0f} µs, {frame / reference:.1f} veces el "
                        f"bucle de referencia ({reference:.0f} µs); máximo {MAX_COST}")
    slowdowns = []
    for game in long_games(games):
        (first, last), (first_reference, last_reference) = (
            map(median, quarters(game[name])) for name in ("frames", "reference"))
        # El equipo puede cambiar de velocidad a mitad: se descuenta con la referencia.
        slowdowns.append((last / last_reference) / (first / first_reference))
    if median(slowdowns) > MAX_SLOWDOWN:
        problems.append(f"{seeds_of(games)}: el final de la partida tarda {median(slowdowns):.1f} veces "
                        f"lo que el principio; máximo {MAX_SLOWDOWN}: algo se acumula y se recorre")
    return problems


def play(player: str = jugador.SCRIPT) -> list[dict] | None:
    """None si Godot falla o no termina: el motivo ya se ha mostrado."""
    with tempfile.TemporaryDirectory() as folder:
        script, player_script, result = (
            Path(folder, name) for name in ("rendimiento.gd", "jugador.gd", "partidas.json"))
        script.write_text(SCRIPT, encoding="utf-8")
        player_script.write_text("extends RefCounted\n" + UNTYPED + player, encoding="utf-8")
        if not check.run_godot("Partidas", [
                "--fixed-fps", "60", "--quit-after", str(MAX_FRAMES), "-s", script.as_posix(), "--",
                player_script.as_posix(), result.as_posix(), *map(str, SEEDS)],
                "Partidas terminadas", timeout=TIMEOUT):
            return None
        return json.loads(result.read_text(encoding="utf-8"))


def problems_in_game(player: str = jugador.SCRIPT) -> list[str]:
    for _ in range(ATTEMPTS):
        games = play(player)
        if games is None:
            return ["no se han podido jugar las partidas"]
        # Los recuentos son exactos: repetir no los cambia.
        if problems := play_problems(games) or leak_problems(games):
            return problems
        if not (problems := time_problems(games)):
            break
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    problems = problems_in_game()
    for problem in problems:
        print(f"  - {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
