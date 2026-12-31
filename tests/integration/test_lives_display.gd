extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")

var _main: Main
var _lives_label: Label


## No espera fotogramas: así el tiempo de la partida es solo el que simula cada test. El
## jugador se queda en el centro, donde ningún enemigo llega a tocarlo en estos tests.
func before_each() -> void:
	_main = MAIN.instantiate()
	add_child_autofree(_main)
	_lives_label = _main.get_node("LivesLabel")


func test_lives_are_shown_at_the_top_center() -> void:
	assert_true(_lives_label.is_visible_in_tree())
	assert_eq(_lives_label.text, "3")
	assert_eq(_lives_label.get_global_rect().get_center().x, 160.0)
	assert_eq(_lives_label.horizontal_alignment, HORIZONTAL_ALIGNMENT_CENTER)
	for other: Label in [_main.get_node("ScoreLabel"), _main.get_node("TimeLabel")]:
		assert_eq(_lives_label.global_position.y, other.global_position.y)
		assert_eq(_lives_label.size.y, other.size.y)
		assert_eq(_lives_label.vertical_alignment, other.vertical_alignment)


func test_lives_go_down_with_each_hit() -> void:
	assert_eq(_lives_label.text, "3")
	_main.hit_player()
	assert_eq(_lives_label.text, "2")
	_main.hit_player()
	assert_eq(_lives_label.text, "2")
	simulate(_main, 1, 1.0)
	assert_eq(_lives_label.text, "2")
	_main.hit_player()
	assert_eq(_lives_label.text, "1")


func test_zero_lives_are_shown_at_the_end() -> void:
	for i: int in 3:
		_main.hit_player()
		simulate(_main, 1, 1.0)
	assert_true(_end_label().visible)
	assert_true(_lives_label.is_visible_in_tree())
	assert_eq(_lives_label.text, "0")


func test_remaining_lives_are_shown_when_time_runs_out() -> void:
	_main.hit_player()
	simulate(_main, 1, 60.0)
	assert_true(_end_label().visible)
	assert_true(_lives_label.is_visible_in_tree())
	assert_eq(_lives_label.text, "2")


func _end_label() -> Label:
	return _main.get_node("EndLabel")
