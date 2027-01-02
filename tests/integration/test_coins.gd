extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")
const AREA: Rect2 = Rect2(0.0, 0.0, 320.0, 180.0)
# Separadas, para que el jugador nunca toque dos a la vez.
const LAYOUT: Array[Vector2] = [
	Vector2(40.0, 40.0),
	Vector2(100.0, 40.0),
	Vector2(220.0, 40.0),
	Vector2(280.0, 40.0),
	Vector2(280.0, 140.0),
]

var _main: Main
var _player: Player


func before_each() -> void:
	_main = MAIN.instantiate()
	add_child_autofree(_main)
	_player = _main.get_node("Player")
	await wait_physics_frames(2)


func test_starts_with_five_free_coins_and_no_points() -> void:
	_assert_five_free_coins()
	assert_eq(_score_text(), "0")


func test_collecting_a_coin_adds_a_point_and_another_appears() -> void:
	await _collect_first_coin()
	await wait_physics_frames(2)
	assert_eq(_score_text(), "1")
	_assert_five_free_coins()


## La moneda nueva prueba primero un sitio ocupado: por el jugador o por cada una de las demás.
func test_new_coin_avoids_the_player_and_the_other_coins(
	index: int = use_parameters([0, 1, 2, 3, 4])
) -> void:
	_main.process_mode = Node.PROCESS_MODE_DISABLED
	_lay_out_coins()
	var coins: Array[Coin] = _coins()
	var collected: Coin = coins.pop_front()
	var obstacles: Array[Node2D] = [_player]
	obstacles.append_array(coins)
	# Da un sitio despejado, donde solo estará el obstáculo.
	var clear_seed: int = 2
	_main._rng.seed = clear_seed
	var first_try: Rect2 = CoinPlacement.random_free_rect(_main._rng, AREA, Coin.SIZE, [])
	obstacles[index].position = first_try.get_center()
	_main._rng.seed = clear_seed
	collected.collected.emit(collected)
	await wait_process_frames(2)
	_assert_five_free_coins()


func test_new_coin_can_be_collected_right_after_it_appears() -> void:
	await _collect_first_coin()
	# Aplazado: se ejecuta tras aparecer la moneda y antes del siguiente paso de física.
	_move_player_to_new_coin.call_deferred()
	await wait_physics_frames(5)
	assert_gt(int(_score_text()), 1)


func test_only_the_player_collects_coins() -> void:
	var other: Area2D = Area2D.new()
	var shape: CollisionShape2D = CollisionShape2D.new()
	shape.shape = RectangleShape2D.new()
	other.add_child(shape)
	other.position = _coins()[0].position
	_main.add_child(other)
	await wait_physics_frames(3)
	assert_eq(_score_text(), "0")


## Vuelve en el mismo paso de física en que se recoge la moneda.
func _collect_first_coin() -> void:
	_lay_out_coins()
	await wait_physics_frames(3)
	_player.position = LAYOUT[0]
	for i: int in 10:
		await get_tree().physics_frame
		if _score_text() != "0":
			return


func _lay_out_coins() -> void:
	var coins: Array[Coin] = _coins()
	for i: int in coins.size():
		coins[i].position = LAYOUT[i]


func _move_player_to_new_coin() -> void:
	for coin: Coin in _coins():
		if coin.position not in LAYOUT:
			_player.position = coin.position


func _assert_five_free_coins() -> void:
	var occupied: Array[Rect2] = [_player.get_rect()]
	assert_eq(_coins().size(), 5)
	for coin: Coin in _coins():
		var rect: Rect2 = coin.get_rect()
		assert_eq(rect.size, Vector2(8.0, 8.0))
		assert_true(AREA.encloses(rect), "%s fuera del área" % rect)
		for other: Rect2 in occupied:
			assert_false(rect.intersects(other, true), "%s toca %s" % [rect, other])
		occupied.append(rect)


func _coins() -> Array[Coin]:
	var coins: Array[Coin] = []
	coins.assign(_main.find_children("*", "Coin", true, false))
	return coins


func _score_text() -> String:
	var label: Label = _main.get_node("ScoreLabel")
	return label.text
