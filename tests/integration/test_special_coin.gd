extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")
const YELLOW: Color = Color(1, 0.8, 0.2)
const PINK: Color = Color(1, 0.4, 0.8)
# Separadas entre sí, del jugador, que empieza en el centro, y del camino de los enemigos.
const LAYOUT: Array[Vector2] = [
	Vector2(30.0, 90.0),
	Vector2(80.0, 90.0),
	Vector2(240.0, 90.0),
	Vector2(290.0, 90.0),
	Vector2(160.0, 160.0),
]

var _main: Main


func before_each() -> void:
	_open_game()


func test_first_special_coin_appears_after_collecting_five() -> void:
	assert_eq(_coins_of(YELLOW).size(), 5)
	for i: int in 4:
		await _collect_normal(1)
		assert_eq(_coins_of(YELLOW).size(), 5, "Tras recoger %d" % (i + 1))
	await _collect_normal(1)
	assert_eq(_coins_of(PINK).size(), 1)
	assert_eq(_coins_of(YELLOW).size(), 4)


func test_special_coin_is_pink_and_the_same_size() -> void:
	await _collect_normal(5)
	var special: Coin = _newest()
	assert_eq(_color(special), PINK)
	for coin: Coin in [special, _coins_of(YELLOW)[0]]:
		var placeholder: ColorRect = coin.get_node("Placeholder")
		var collision: CollisionShape2D = coin.get_node("CollisionShape2D")
		assert_eq(coin.get_rect().size, Vector2(8.0, 8.0))
		assert_eq(placeholder.get_global_rect(), coin.get_rect())
		assert_eq(collision.shape.get_rect().size, Vector2(8.0, 8.0))


func test_touching_the_special_coin_adds_five_points() -> void:
	await _collect_normal(5)
	assert_eq(_score_text(), "5")
	var special: Coin = _newest()
	var coins: Array[Coin] = _coins()
	for i: int in coins.size():
		coins[i].position = LAYOUT[i]
	_main.process_mode = Node.PROCESS_MODE_INHERIT
	await wait_physics_frames(3)
	assert_eq(_score_text(), "5")
	var player: Player = _main.get_node("Player")
	player.position = special.position
	await wait_physics_frames(5)
	assert_eq(_score_text(), "10")
	assert_false(is_instance_valid(special))
	assert_eq(_coins().size(), 5)
	assert_eq(_coins_of(YELLOW).size(), 5)


func test_next_special_coin_appears_ten_coins_later() -> void:
	await _collect_normal(5)
	await _collect(_newest())
	assert_eq(_score_text(), "10")
	for i: int in 8:
		await _collect_normal(1)
		assert_eq(_coins_of(PINK).size(), 0, "Tras recoger %d" % (i + 7))
	await _collect_normal(1)
	assert_eq(_score_text(), "19")
	assert_eq(_coins_of(PINK).size(), 1)


func test_special_coin_stays_until_collected() -> void:
	await _collect_normal(5)
	var special: Coin = _newest()
	var start: Vector2 = special.position
	await _collect_normal(9)
	assert_eq(_coins_of(PINK), [special] as Array[Coin])
	await _collect_normal(1)
	assert_eq(_coins().size(), 5)
	assert_eq(_coins_of(PINK), [special, _newest()] as Array[Coin])
	assert_eq(special.position, start)


func test_each_game_starts_its_own_count() -> void:
	await _collect_normal(3)
	_main.free()
	_open_game()
	await _collect_normal(4)
	assert_eq(_coins_of(PINK).size(), 0)
	await _collect_normal(1)
	assert_eq(_coins_of(PINK).size(), 1)


## Queda desactivado: ni avanza el tiempo ni las monedas, que aparecen al azar, tocan a nadie.
func _open_game() -> void:
	_main = MAIN.instantiate()
	_main.process_mode = Node.PROCESS_MODE_DISABLED
	add_child_autofree(_main)


## Recoge siempre la normal más antigua.
func _collect_normal(count: int) -> void:
	for i: int in count:
		await _collect(_coins_of(YELLOW)[0])


func _collect(coin: Coin) -> void:
	coin.collected.emit(coin)
	await wait_process_frames(2)


func _newest() -> Coin:
	return _coins().back()


func _coins() -> Array[Coin]:
	var coins: Array[Coin] = []
	coins.assign(_main.get_node("Coins").get_children())
	return coins


func _coins_of(color: Color) -> Array[Coin]:
	return _coins().filter(func(coin: Coin) -> bool: return _color(coin) == color)


func _color(coin: Coin) -> Color:
	var placeholder: ColorRect = coin.get_node("Placeholder")
	return placeholder.color


func _score_text() -> String:
	var label: Label = _main.get_node("ScoreLabel")
	return label.text
