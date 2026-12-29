class_name Enemy
extends Node2D

const SIZE: Vector2 = Vector2(16.0, 16.0)

@onready var _patrol: EnemyPatrol = EnemyPatrol.new(position.x)


func advance(delta: float) -> void:
	_patrol.advance(delta)
	position.x = _patrol.x()


func get_rect() -> Rect2:
	return Rect2(position - SIZE / 2.0, SIZE)
