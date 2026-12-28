extends GutTest


func after_each() -> void:
	Input.action_release("ui_right")


func test_player_moves_right_with_input() -> void:
	var packed: PackedScene = load("res://scenes/main.tscn")
	var main: Node = add_child_autofree(packed.instantiate())
	var player: Player = main.get_node("Player")
	var start_x: float = player.position.x
	Input.action_press("ui_right")
	await wait_physics_frames(5)
	assert_gt(player.position.x, start_x)
