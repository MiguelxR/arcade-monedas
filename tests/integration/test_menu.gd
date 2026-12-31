extends GutTest

const MENU: PackedScene = preload("res://scenes/menu.tscn")
const MAIN: PackedScene = preload("res://scenes/main.tscn")

var _path: String
var _previous_scene: Node


## `user://` se comparte entre worktrees: cada test usa un archivo propio.
func before_each() -> void:
	_path = "user://test_menu_%d_%d.txt" % [OS.get_process_id(), Time.get_ticks_usec()]
	_previous_scene = get_tree().current_scene


func after_each() -> void:
	if get_tree().current_scene != _previous_scene:
		get_tree().current_scene.free()
		get_tree().current_scene = _previous_scene
	if FileAccess.file_exists(_path):
		DirAccess.remove_absolute(_path)


func test_game_starts_in_the_menu() -> void:
	assert_eq(ProjectSettings.get_setting("application/run/main_scene"), MENU.resource_path)


func test_menu_shows_title_play_and_record_centered_in_order() -> void:
	var menu: Menu = _open_menu()
	await wait_process_frames(2)
	var bottom: float = 0.0
	var texts: Dictionary[String, String] = {
		"TitleLabel": "Arcade de monedas", "PlayButton": "Jugar", "HighScoreLabel": "Récord: 0"
	}
	for item_name: String in texts:
		var item: Control = menu.get_node("Items").get_node(item_name)
		assert_true(item.is_visible_in_tree(), item_name)
		assert_eq(item.get("text"), texts[item_name])
		assert_almost_eq(item.get_global_rect().get_center().x, 160.0, 1.0, item_name)
		assert_gt(item.get_global_rect().position.y, bottom, item_name)
		bottom = item.get_global_rect().end.y
	assert_lt(bottom, 180.0)


func test_menu_shows_the_saved_record() -> void:
	var file: FileAccess = FileAccess.open(_path, FileAccess.WRITE)
	file.store_string("12")
	file.close()
	assert_eq(_record_text(_open_menu()), "Récord: 12")


func test_enter_on_the_menu_opens_a_new_game() -> void:
	_open_menu()
	_press(KEY_ENTER)
	await wait_process_frames(3)
	_assert_new_game()


## El menú va en una capa por encima del panel de GUT, que si no recibiría el clic.
func test_click_on_play_opens_a_new_game() -> void:
	var layer: CanvasLayer = CanvasLayer.new()
	layer.layer = 1000
	var menu: Menu = MENU.instantiate()
	menu.high_score_path = _path
	layer.add_child(menu)
	_open_scene(layer)
	await wait_process_frames(2)
	var button: Button = menu.get_node("Items/PlayButton")
	for pressed: bool in [true, false]:
		var click: InputEventMouseButton = InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = button.get_global_rect().get_center()
		get_viewport().push_input(click, true)
	await wait_process_frames(3)
	_assert_new_game()


func test_enter_after_the_end_returns_to_the_menu() -> void:
	for key: Key in [KEY_ENTER, KEY_KP_ENTER]:
		var main: Main = _open_game()
		simulate(main, 1, 60.0)
		_press(key)
		await wait_process_frames(3)
		assert_true(get_tree().current_scene is Menu)


func test_enter_after_losing_all_lives_returns_to_the_menu() -> void:
	var main: Main = _open_game()
	for i: int in 3:
		main.hit_player()
		simulate(main, 1, 1.0)
	_press(KEY_ENTER)
	await wait_process_frames(3)
	assert_true(get_tree().current_scene is Menu)


## La misma pulsación no debe volver al menú y además activar «Jugar».
func test_holding_enter_after_the_end_stays_in_the_menu() -> void:
	var main: Main = _open_game()
	simulate(main, 1, 60.0)
	_send(KEY_ENTER, true)
	await wait_process_frames(3)
	_send(KEY_ENTER, true, true)
	_send(KEY_ENTER, false)
	await wait_process_frames(3)
	assert_true(get_tree().current_scene is Menu)


func test_enter_held_since_before_the_end_does_not_leave_the_game() -> void:
	var main: Main = _open_game()
	_send(KEY_ENTER, true)
	simulate(main, 1, 60.0)
	_send(KEY_ENTER, true, true)
	_send(KEY_ENTER, false)
	await wait_process_frames(3)
	assert_eq(get_tree().current_scene, main)


func test_enter_does_nothing_before_the_end_even_paused() -> void:
	var main: Main = _open_game()
	_press(KEY_ENTER)
	await wait_process_frames(3)
	assert_eq(get_tree().current_scene, main)
	_press(KEY_P)
	_press(KEY_ENTER)
	await wait_process_frames(3)
	assert_eq(get_tree().current_scene, main)
	var pause_label: Label = main.get_node("PauseLabel")
	assert_true(pause_label.visible)


func test_other_keys_do_not_leave_a_finished_game() -> void:
	var main: Main = _open_game()
	simulate(main, 1, 60.0)
	for key: Key in [KEY_P, KEY_SPACE]:
		_press(key)
	await wait_process_frames(3)
	assert_eq(get_tree().current_scene, main)


func _open_menu() -> Menu:
	var menu: Menu = MENU.instantiate()
	menu.high_score_path = _path
	_open_scene(menu)
	return menu


## Queda desactivado: el tiempo solo avanza con `simulate` y ninguna moneda suma puntos.
func _open_game() -> Main:
	var main: Main = MAIN.instantiate()
	main.high_score_path = _path
	_open_scene(main)
	main.set_physics_process(false)
	main.get_node("Coins").process_mode = Node.PROCESS_MODE_DISABLED
	return main


## Como al jugar: el cambio de escena sustituye a la escena actual.
func _open_scene(scene: Node) -> void:
	var current: Node = get_tree().current_scene
	if current != null and current != _previous_scene:
		current.free()
	get_tree().root.add_child(scene)
	get_tree().current_scene = scene


func _record_text(menu: Menu) -> String:
	var label: Label = menu.get_node("Items/HighScoreLabel")
	return label.text


func _assert_new_game() -> void:
	var main: Main = get_tree().current_scene as Main
	assert_not_null(main)
	if main == null:
		return
	for label_name: String in ["EndLabel", "PauseLabel"]:
		var label: Label = main.get_node(label_name)
		assert_false(label.visible, label_name)
	var expected: Dictionary[String, String] = {
		"ScoreLabel": "0", "TimeLabel": "60", "LivesLabel": "3"
	}
	for label_name: String in expected:
		var label: Label = main.get_node(label_name)
		assert_eq(label.text, expected[label_name], label_name)


func _press(key: Key) -> void:
	_send(key, true)
	_send(key, false)


## Pasa por la ventana, como una pulsación real.
func _send(key: Key, pressed: bool, echo: bool = false) -> void:
	var event: InputEventKey = InputEventKey.new()
	event.keycode = key
	event.pressed = pressed
	event.echo = echo
	get_viewport().push_input(event)
