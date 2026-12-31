extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")
const STEP: float = 1.0 / 60.0
# Un píxel de diferencia, lo que admite la especificación.
const MARGIN: Vector2 = Vector2.ONE
# Lejos del jugador, que empieza en el centro, para que no recoja ninguna por azar.
const LAYOUT: Array[Vector2] = [
	Vector2(40.0, 40.0),
	Vector2(100.0, 40.0),
	Vector2(220.0, 40.0),
	Vector2(280.0, 40.0),
	Vector2(280.0, 140.0),
]

var _main: Main
var _player: Player


## No espera fotogramas: así el tiempo de la partida es solo el que simula cada test.
func before_each() -> void:
	_open_game()


func after_each() -> void:
	Input.action_release("ui_right")


func test_p_shows_and_hides_the_pause_text() -> void:
	var pause_label: Label = _label("PauseLabel")
	assert_false(pause_label.visible)
	_press_p()
	assert_true(pause_label.is_visible_in_tree())
	assert_eq(pause_label.text, "Pausa")
	assert_eq(pause_label.get_global_rect().get_center(), Vector2(160.0, 90.0))
	assert_eq(pause_label.horizontal_alignment, HORIZONTAL_ALIGNMENT_CENTER)
	assert_eq(pause_label.vertical_alignment, VERTICAL_ALIGNMENT_CENTER)
	_press_p()
	assert_false(pause_label.visible)


func test_score_time_and_lives_stay_visible() -> void:
	var coin: Coin = _coins()[0]
	coin.collected.emit(coin)
	_main.hit_player()
	simulate(_main, 1, 10.5)
	_press_p()
	simulate(_main, 1, 5.0)
	var expected: Dictionary[String, String] = {
		"ScoreLabel": "1", "TimeLabel": "50", "LivesLabel": "2"
	}
	for label_name: String in expected:
		assert_true(_label(label_name).is_visible_in_tree(), label_name)
		assert_eq(_label(label_name).text, expected[label_name], label_name)


func test_holding_p_pauses_only_once() -> void:
	_send_p(true)
	# Se mira tras cada repetición: un número par de cambios no se notaría al final.
	for i: int in 3:
		_send_p(true, true)
		assert_true(_label("PauseLabel").visible)
	_send_p(false)
	assert_true(_label("PauseLabel").visible)
	simulate(_main, 1, 5.0)
	assert_eq(_label("TimeLabel").text, "60")


func test_p_does_nothing_after_the_end() -> void:
	simulate(_main, 1, 60.0)
	await _assert_p_does_nothing()
	_main.free()
	_open_game()
	for i: int in 3:
		_main.hit_player()
		simulate(_main, 1, 1.0)
	assert_eq(_label("LivesLabel").text, "0")
	await _assert_p_does_nothing()


func test_time_stops_while_paused() -> void:
	simulate(_main, 1, 10.5)
	_press_p()
	simulate(_main, 1, 100.0)
	assert_eq(_label("TimeLabel").text, "50")
	_press_p()
	simulate(_main, 1, 1.0)
	assert_eq(_label("TimeLabel").text, "49")


func test_enemies_stop_while_paused() -> void:
	simulate(_main, 60, STEP)
	_press_p()
	simulate(_main, 300, STEP)
	_assert_enemies(Vector2(80.0, 45.0), Vector2(240.0, 135.0))
	_press_p()
	simulate(_main, 60, STEP)
	_assert_enemies(Vector2(120.0, 45.0), Vector2(200.0, 135.0))


func test_paused_time_does_not_speed_up_enemies() -> void:
	simulate(_main, 300, STEP)
	_press_p()
	simulate(_main, 1200, STEP)
	_press_p()
	simulate(_main, 120, STEP)
	_assert_enemies(Vector2(240.0, 45.0), Vector2(80.0, 135.0))
	simulate(_main, 180, STEP)
	_assert_enemies(Vector2(120.0, 45.0), Vector2(200.0, 135.0))
	simulate(_main, 60, STEP)
	_assert_enemies(Vector2(68.0, 45.0), Vector2(252.0, 135.0))


func test_player_stops_while_paused() -> void:
	assert_true(await _player_moves())
	_press_p()
	assert_false(await _player_moves())
	_press_p()
	assert_true(await _player_moves())


func test_invulnerability_stops_while_paused() -> void:
	_main.hit_player()
	simulate(_main, 1, 0.5)
	_press_p()
	simulate(_main, 1, 5.0)
	_press_p()
	simulate(_main, 1, 0.4)
	_main.hit_player()
	assert_eq(_label("LivesLabel").text, "2")
	simulate(_main, 1, 0.2)
	_main.hit_player()
	assert_eq(_label("LivesLabel").text, "1")


func test_blinking_stops_while_paused() -> void:
	_main.hit_player()
	simulate(_main, 1, 0.05)
	_assert_visibility_is_kept_while_paused(false)
	simulate(_main, 1, 0.1)
	assert_true(_player.visible)
	# Han pasado 0,15 s desde el golpe.
	_assert_visibility_is_kept_while_paused(true)
	simulate(_main, 1, 0.1)
	assert_false(_player.visible)


func test_coin_reached_when_pausing_still_counts() -> void:
	await wait_physics_frames(3)
	var reached: Coin = _coins()[0]
	_player.position = reached.position
	_press_p()
	# El motor aún no ha avisado del contacto.
	assert_eq(_label("ScoreLabel").text, "0")
	await wait_physics_frames(5)
	assert_true(_label("PauseLabel").visible)
	assert_eq(_label("ScoreLabel").text, "1")
	assert_false(is_instance_valid(reached))
	assert_eq(_coins().size(), 5)


func _open_game() -> void:
	_main = MAIN.instantiate()
	add_child_autofree(_main)
	_player = _main.get_node("Player")
	# El perseguidor se aparta más de lo que puede recorrer, para que no golpee al jugador.
	var chaser: Enemy = _main.get_node("ChasingEnemy")
	chaser.position = Vector2(4000.0, 90.0)
	var coins: Array[Coin] = _coins()
	for i: int in coins.size():
		coins[i].position = LAYOUT[i]


func _press_p() -> void:
	_send_p(true)
	_send_p(false)


## Pasa por la ventana, como una pulsación real.
func _send_p(pressed: bool, echo: bool = false) -> void:
	var event: InputEventKey = InputEventKey.new()
	event.keycode = KEY_P
	event.pressed = pressed
	event.echo = echo
	get_viewport().push_input(event)


## Pulsa P dos veces: la segunda podría reanudar al jugador.
func _assert_p_does_nothing() -> void:
	for i: int in 2:
		_press_p()
		assert_true(_label("EndLabel").is_visible_in_tree())
		assert_false(_label("PauseLabel").visible)
		assert_false(await _player_moves())


## Mira varios instantes de la pausa: el parpadeo podría cambiar y volver.
func _assert_visibility_is_kept_while_paused(expected: bool) -> void:
	_press_p()
	for i: int in 15:
		simulate(_main, 1, 0.1)
		assert_eq(_player.visible, expected)
	_press_p()


func _assert_enemies(top: Vector2, bottom: Vector2) -> void:
	var top_enemy: Enemy = _main.get_node("TopEnemy")
	var bottom_enemy: Enemy = _main.get_node("BottomEnemy")
	assert_almost_eq(top_enemy.position, top, MARGIN)
	assert_almost_eq(bottom_enemy.position, bottom, MARGIN)


func _player_moves() -> bool:
	var start: Vector2 = _player.position
	Input.action_press("ui_right")
	await wait_physics_frames(5)
	return _player.position != start


func _coins() -> Array[Coin]:
	var coins: Array[Coin] = []
	coins.assign(_main.find_children("*", "Coin", true, false))
	return coins


func _label(label_name: String) -> Label:
	return _main.get_node(label_name)
