extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")
const AREA: Rect2 = Rect2(0.0, 0.0, 320.0, 180.0)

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
	for expected: int in [1, 2, 3]:
		_player.position = _coins()[0].position
		await wait_physics_frames(3)
		assert_eq(_score_text(), str(expected))
		_assert_five_free_coins()


func test_only_the_player_collects_coins() -> void:
	var other: Area2D = Area2D.new()
	var shape: CollisionShape2D = CollisionShape2D.new()
	shape.shape = RectangleShape2D.new()
	other.add_child(shape)
	other.position = _coins()[0].position
	_main.add_child(other)
	await wait_physics_frames(3)
	assert_eq(_score_text(), "0")


func _assert_five_free_coins() -> void:
	var occupied: Array[Rect2] = [_player.get_rect()]
	assert_eq(_coins().size(), 5)
	for coin: Coin in _coins():
		var rect: Rect2 = coin.get_rect()
		assert_eq(rect.size, Vector2(8.0, 8.0))
		assert_true(AREA.encloses(rect), "%s fuera del área" % rect)
		for other: Rect2 in occupied:
			assert_false(rect.intersects(other), "%s se solapa con %s" % [rect, other])
		occupied.append(rect)


func _coins() -> Array[Coin]:
	var coins: Array[Coin] = []
	coins.assign(_main.find_children("*", "Coin", true, false))
	return coins


func _score_text() -> String:
	var label: Label = _main.get_node("ScoreLabel")
	return label.text
