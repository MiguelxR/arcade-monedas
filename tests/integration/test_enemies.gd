extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")
const STEP: float = 1.0 / 60.0
# Un píxel de diferencia, lo que admite la especificación.
const MARGIN: Vector2 = Vector2.ONE
const CORNER: Vector2 = Vector2(4.0, 176.0)

var _main: Main
var _player: Player
var _enemies: Array[Enemy] = []


## No espera fotogramas: así el tiempo de la partida es solo el que simula cada test.
func before_each() -> void:
	_main = MAIN.instantiate()
	add_child_autofree(_main)
	_player = _main.get_node("Player")
	_enemies.assign([_main.get_node("TopEnemy"), _main.get_node("BottomEnemy")])
	# El perseguidor se aparta más de lo que puede recorrer: aquí solo se prueban los que patrullan.
	var chaser: Enemy = _main.get_node("ChasingEnemy")
	chaser.position = Vector2(4000.0, 90.0)
	# Las monedas salen al azar: se apartan donde no va nadie.
	for coin: Node2D in _main.find_children("*", "Coin", true, false):
		coin.position = CORNER


func test_starts_with_two_red_enemies() -> void:
	assert_eq(_enemies.size(), 2)
	_assert_positions(Vector2(40.0, 45.0), Vector2(280.0, 135.0))
	for enemy: Enemy in _enemies:
		var square: ColorRect = enemy.find_children("*", "ColorRect", true, false)[0]
		assert_true(square.is_visible_in_tree())
		assert_eq(square.color, Color(1.0, 0.2, 0.2))
		var drawn: Rect2 = square.get_global_rect()
		assert_eq(drawn.size, Vector2(16.0, 16.0))
		assert_eq(drawn.get_center(), enemy.position)


func test_enemies_patrol_at_their_own_height() -> void:
	simulate(_main, 60, STEP)
	_assert_positions(Vector2(80.0, 45.0), Vector2(240.0, 135.0))
	simulate(_main, 360, STEP)
	_assert_positions(Vector2(240.0, 45.0), Vector2(80.0, 135.0))


func test_both_enemies_speed_up() -> void:
	simulate(_main, 600, STEP)
	_assert_positions(Vector2(120.0, 45.0), Vector2(200.0, 135.0))
	simulate(_main, 60, STEP)
	_assert_positions(Vector2(68.0, 45.0), Vector2(252.0, 135.0))


func test_touching_an_enemy_takes_a_life() -> void:
	simulate(_main, 1, STEP)
	assert_eq(_lives(), "3")
	assert_true(_player.visible)
	_player.position = _enemies[0].position
	simulate(_main, 1, STEP)
	assert_eq(_lives(), "2")
	assert_false(_player.visible)
	_player.position = Vector2(160.0, 90.0)
	simulate(_main, 66, STEP)
	assert_eq(_lives(), "2")
	assert_true(_player.visible)
	_player.position = _enemies[1].position
	simulate(_main, 1, STEP)
	assert_eq(_lives(), "1")
	assert_false(_player.visible)


func test_sharing_an_edge_is_not_a_hit() -> void:
	_player.position = Vector2(40.0, 61.0)
	simulate(_main, 5, STEP)
	assert_eq(_lives(), "3")
	_player.position = Vector2(40.0, 60.0)
	simulate(_main, 1, STEP)
	assert_eq(_lives(), "2")


func test_enemy_passing_by_takes_one_life() -> void:
	_player.position = Vector2(160.0, 45.0)
	simulate(_main, 150, STEP)
	assert_eq(_lives(), "3")
	simulate(_main, 150, STEP)
	assert_eq(_lives(), "2")


## Junto al extremo, el enemigo va y vuelve sin dejar de tocar al jugador durante 1,2 s.
func test_staying_in_contact_takes_another_life() -> void:
	_player.position = Vector2(272.0, 45.0)
	for i: int in 360:
		simulate(_main, 1, STEP)
		if _lives() != "3":
			break
	assert_eq(_lives(), "2")
	simulate(_main, 54, STEP)
	assert_eq(_lives(), "2")
	simulate(_main, 12, STEP)
	assert_eq(_lives(), "1")


func test_enemies_stop_when_lives_run_out() -> void:
	# Persigue al enemigo durante algo más de 2 s, lo que tardan en llegar tres golpes.
	for i: int in 126:
		_player.position = _enemies[0].position
		simulate(_main, 1, STEP)
	assert_eq(_lives(), "0")
	assert_true(_end_label().visible)
	_assert_enemies_are_stopped()


func test_enemies_stop_when_time_runs_out() -> void:
	simulate(_main, 1, 59.5)
	assert_false(_end_label().visible)
	_assert_positions(Vector2(210.0, 45.0), Vector2(110.0, 135.0))
	simulate(_main, 1, 0.5)
	assert_true(_end_label().visible)
	_assert_enemies_are_stopped()
	for enemy: Enemy in _enemies:
		_player.position = enemy.position
		simulate(_main, 5, STEP)
		assert_eq(_lives(), "3")


func _assert_positions(top: Vector2, bottom: Vector2) -> void:
	assert_almost_eq(_enemies[0].position, top, MARGIN)
	assert_almost_eq(_enemies[1].position, bottom, MARGIN)


## Comprueba cada paso: un enemigo en marcha puede dar la vuelta y acabar donde empezó.
func _assert_enemies_are_stopped() -> void:
	var top: Vector2 = _enemies[0].position
	var bottom: Vector2 = _enemies[1].position
	for i: int in 60:
		simulate(_main, 1, STEP)
		assert_eq(_enemies[0].position, top)
		assert_eq(_enemies[1].position, bottom)


func _lives() -> String:
	var label: Label = _main.get_node("LivesLabel")
	return label.text


func _end_label() -> Label:
	return _main.get_node("EndLabel")
