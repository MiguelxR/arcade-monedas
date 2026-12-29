class_name Player
extends Area2D

const HALF_SIZE: Vector2 = Vector2(8.0, 8.0)


func _physics_process(delta: float) -> void:
	var direction: Vector2 = Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	position = PlayerMotion.next_position(
		position, direction, delta, get_viewport_rect(), HALF_SIZE
	)


func get_rect() -> Rect2:
	return Rect2(position - HALF_SIZE, HALF_SIZE * 2.0)
