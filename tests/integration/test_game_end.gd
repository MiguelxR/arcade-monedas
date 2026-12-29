extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")

var _main: Main
var _player: Player


func before_each() -> void:
	_main = MAIN.instantiate()
	add_child_autofree(_main)
	_player = _main.get_node("Player")
	await wait_physics_frames(2)


func after_each() -> void:
	Input.action_release("ui_right")


func test_clock_starts_at_sixty() -> void:
	assert_eq(_label("TimeLabel").text, "60")
	assert_false(_label("EndLabel").visible)


func test_game_goes_on_during_the_last_second() -> void:
	simulate(_main, 1, 59.5)
	assert_eq(_label("TimeLabel").text, "1")
	assert_false(_label("EndLabel").visible)
	assert_true(await _player_moves())


func test_game_ends_when_the_clock_reaches_zero() -> void:
	simulate(_main, 1, 60.0)
	assert_eq(_label("TimeLabel").text, "0")
	assert_true(_label("EndLabel").visible)
	assert_true(_label("ScoreLabel").visible)
	assert_false(await _player_moves())


func test_coins_do_not_count_after_the_end() -> void:
	simulate(_main, 1, 60.0)
	var coin: Coin = _main.find_children("*", "Coin", true, false)[0]
	coin.position = _player.position
	await wait_physics_frames(5)
	assert_eq(_label("ScoreLabel").text, "0")


func _player_moves() -> bool:
	var start: Vector2 = _player.position
	Input.action_press("ui_right")
	await wait_physics_frames(5)
	return _player.position != start


func _label(label_name: String) -> Label:
	return _main.get_node(label_name)
