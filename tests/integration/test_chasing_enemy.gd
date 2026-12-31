extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")
const PURPLE: Color = Color(0.6, 0.3, 0.9)
const STEP: float = 1.0 / 60.0
# Un píxel de diferencia, lo que admite la especificación.
const MARGIN: Vector2 = Vector2.ONE
const START: Vector2 = Vector2(312.0, 8.0)
const CENTER: Vector2 = Vector2(160.0, 90.0)
const FAR_CORNER: Vector2 = Vector2(8.0, 172.0)

var _main: Main
var _player: Player
var _chaser: Enemy
var _coins: Array[Coin] = []


## No espera fotogramas: así el tiempo de la partida es solo el que simula cada test.
func before_each() -> void:
	_main = MAIN.instantiate()
	add_child_autofree(_main)
	_player = _main.get_node("Player")
	_chaser = _main.get_node("ChasingEnemy")
	# Las monedas salen al azar: se apartan donde no va nadie.
	_coins.assign(_main.find_children("*", "Coin", true, false))
	for coin: Coin in _coins:
		coin.position = Vector2(4.0, 100.0)


func test_starts_with_one_purple_enemy() -> void:
	var enemies: Array[Node] = _main.find_children("*", "Enemy", true, false)
	assert_eq(enemies.size(), 3)
	var purple: Array[ColorRect] = []
	for enemy: Node in enemies:
		var square: ColorRect = enemy.get_node("Placeholder")
		if square.color == PURPLE:
			purple.append(square)
	assert_eq(purple.size(), 1)
	assert_true(purple[0].is_visible_in_tree())
	assert_eq(purple[0].get_global_rect(), Rect2(304.0, 0.0, 16.0, 16.0))
	assert_eq(_chaser.get_rect(), purple[0].get_global_rect())


func test_goes_straight_to_the_player() -> void:
	_player.position = CENTER
	_play_seconds(1.0)
	_assert_chaser_at(Vector2(285.6, 22.2))
	_play_seconds(4.0)
	_assert_chaser_at(Vector2(180.0, 79.2))


func test_follows_the_player_when_it_moves() -> void:
	_player.position = Vector2(160.0, 8.0)
	_play_seconds(1.0)
	_assert_chaser_at(Vector2(282.0, 8.0))
	_player.position = Vector2(282.0, 172.0)
	_play_seconds(1.0)
	_assert_chaser_at(Vector2(282.0, 38.0))


func test_speeds_up_during_the_game() -> void:
	_player.position = FAR_CORNER
	_play_seconds(9.0)
	_assert_chaser_at(Vector2(74.4, 136.2))
	_play_seconds(1.0)
	_assert_chaser_at(Vector2(48.0, 150.4))
	_play_seconds(1.0)
	_assert_chaser_at(Vector2(14.5, 168.5))


func test_staying_still_loses_every_life() -> void:
	_player.position = CENTER
	_play_seconds(5.1)
	for remaining: int in [2, 1, 0]:
		assert_eq(_lives(), str(remaining + 1))
		assert_false(_end_label().visible)
		_play_seconds(0.1)
		assert_eq(_lives(), str(remaining))
		_play_seconds(0.9)
	assert_true(_end_label().is_visible_in_tree())


func test_keeps_chasing_an_invulnerable_player() -> void:
	_player.position = CENTER
	_main.hit_player()
	_play_seconds(0.9)
	_assert_chaser_at(Vector2(288.2, 20.8))


func test_two_enemies_at_once_take_one_life() -> void:
	var patrolling: Enemy = _main.get_node("TopEnemy")
	_player.position = patrolling.position
	_chaser.position = patrolling.position
	_play_seconds(0.1)
	for enemy: Enemy in [patrolling, _chaser]:
		assert_true(enemy.get_rect().intersects(_player.get_rect()))
	assert_eq(_lives(), "2")


func test_nothing_slows_the_chaser_down() -> void:
	var coin: Coin = _coins[0]
	coin.position = Vector2(55.0, 45.0)
	_chaser.position = Vector2(40.0, 45.0)
	_player.position = Vector2(300.0, 45.0)
	_play_seconds(0.5)
	# Encima de la moneda, deja al motor avisar de los contactos sin que avance la partida.
	_main.set_physics_process(false)
	await wait_physics_frames(3)
	_play_seconds(0.5)
	_assert_chaser_at(Vector2(70.0, 45.0))
	assert_true(is_instance_valid(coin))
	assert_eq(coin.position, Vector2(55.0, 45.0))
	assert_eq(_label("ScoreLabel").text, "0")


func test_chaser_stops_while_paused() -> void:
	_player.position = FAR_CORNER
	_play_seconds(5.0)
	_press_p()
	for i: int in 20:
		_play_seconds(1.0)
		_assert_chaser_at(Vector2(180.0, 79.2))
	_press_p()
	_play_seconds(5.0)
	_assert_chaser_at(Vector2(48.0, 150.4))
	_play_seconds(1.0)
	_assert_chaser_at(Vector2(14.5, 168.5))


func test_chaser_stops_when_the_game_ends() -> void:
	_player.position = FAR_CORNER
	for i: int in 3:
		_main.hit_player()
		_play_seconds(1.0)
	assert_eq(_lives(), "0")
	_assert_chaser_is_stopped()
	_main.free()
	before_each()
	_player.position = FAR_CORNER
	# Empieza tan lejos que no llega: un golpe dejaría al jugador invulnerable al final.
	_chaser.position = Vector2(4000.0, 90.0)
	simulate(_main, 1, 59.5)
	_chaser.position = START
	simulate(_main, 1, 0.5)
	_assert_chaser_is_stopped()
	_player.position = _chaser.position
	_play_seconds(0.1)
	assert_eq(_lives(), "3")


func _play_seconds(seconds: float) -> void:
	simulate(_main, roundi(seconds * 60.0), STEP)


func _press_p() -> void:
	var event: InputEventKey = InputEventKey.new()
	event.keycode = KEY_P
	event.pressed = true
	get_viewport().push_input(event)


func _assert_chaser_at(expected: Vector2) -> void:
	assert_almost_eq(_chaser.position, expected, MARGIN)


func _assert_chaser_is_stopped() -> void:
	assert_true(_end_label().visible)
	var stopped_at: Vector2 = _chaser.position
	assert_gt(stopped_at.distance_to(_player.position), 100.0)
	_play_seconds(1.0)
	assert_eq(_chaser.position, stopped_at)


func _lives() -> String:
	return _label("LivesLabel").text


func _end_label() -> Label:
	return _label("EndLabel")


func _label(label_name: String) -> Label:
	return _main.get_node(label_name)
