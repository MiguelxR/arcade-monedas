extends GutTest

const MAIN: PackedScene = preload("res://scenes/main.tscn")

var _path: String
var _main: Main


## `user://` se comparte entre worktrees: cada test usa un archivo propio.
func before_each() -> void:
	_path = "user://test_high_score_%d_%d.txt" % [OS.get_process_id(), Time.get_ticks_usec()]


func after_each() -> void:
	if FileAccess.file_exists(_path):
		DirAccess.remove_absolute(_path)


func test_record_is_saved_when_time_runs_out() -> void:
	_save("5")
	await _open_game_with_points(6)
	_run_out_of_time()
	assert_eq(_saved(), "6")


func test_record_is_saved_when_lives_run_out() -> void:
	_save("5")
	await _open_game_with_points(6)
	for i: int in 3:
		assert_eq(_saved(), "5")
		_main.hit_player()
		simulate(_main, 1, 1.0)
	assert_eq(_label("LivesLabel").text, "0")
	assert_eq(_saved(), "6")


func test_tie_or_lower_score_keeps_the_saved_record() -> void:
	for points: int in [5, 4]:
		_save("5")
		await _open_game_with_points(points)
		_run_out_of_time()
		assert_eq(_saved(), "5", "Con %d puntos" % points)


func test_record_survives_reopening_the_game() -> void:
	await _open_game_with_points(3)
	_run_out_of_time()
	assert_eq(_saved(), "3")
	await _open_game_with_points(2)
	_run_out_of_time()
	assert_eq(_saved(), "3")
	await _open_game_with_points(4)
	_run_out_of_time()
	assert_eq(_saved(), "4")


func test_unfinished_game_does_not_save() -> void:
	_save("5")
	await _open_game_with_points(6)
	simulate(_main, 1, 59.5)
	assert_eq(_label("TimeLabel").text, "1")
	assert_eq(_saved(), "5")
	_main.free()
	assert_eq(_saved(), "5")


func test_zero_points_do_not_create_a_record() -> void:
	await _open_game_with_points(0)
	_run_out_of_time()
	assert_false(FileAccess.file_exists(_path))


func test_damaged_file_counts_as_no_record() -> void:
	for content: String in ["", "hola", "-5"]:
		_save(content)
		await _open_game_with_points(0)
		_run_out_of_time()
		assert_eq(_saved(), content, "Con 0 puntos y el archivo «%s»" % content)
		await _open_game_with_points(1)
		_run_out_of_time()
		assert_eq(_saved(), "1", "Con el archivo «%s»" % content)


func test_game_ends_even_if_saving_fails() -> void:
	_path = "user://no_existe_%d/high_score.txt" % OS.get_process_id()
	await _open_game_with_points(1)
	_run_out_of_time()
	assert_false(FileAccess.file_exists(_path))
	assert_true(_label("EndLabel").is_visible_in_tree())
	assert_true(_label("ScoreLabel").is_visible_in_tree())
	assert_eq(_label("ScoreLabel").text, "1")


## Abre el juego de nuevo. Queda desactivado para que el tiempo solo avance con `simulate` y
## ninguna moneda, que aparecen al azar, toque al jugador y sume un punto de más.
func _open_game_with_points(points: int) -> void:
	if is_instance_valid(_main):
		_main.free()
	_main = MAIN.instantiate()
	_main.high_score_path = _path
	_main.process_mode = Node.PROCESS_MODE_DISABLED
	add_child_autofree(_main)
	for i: int in points:
		var coin: Coin = _main.get_node("Coins").get_child(0)
		coin.collected.emit(coin)
		await wait_process_frames(2)
	assert_eq(_label("ScoreLabel").text, str(points))


func _run_out_of_time() -> void:
	simulate(_main, 1, 60.0)
	assert_true(_label("EndLabel").visible)


func _save(content: String) -> void:
	var file: FileAccess = FileAccess.open(_path, FileAccess.WRITE)
	file.store_string(content)


func _saved() -> String:
	return FileAccess.get_file_as_string(_path)


func _label(label_name: String) -> Label:
	return _main.get_node(label_name)
