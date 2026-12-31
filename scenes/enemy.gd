class_name Enemy
extends Node2D

const SIZE: Vector2 = Vector2(16.0, 16.0)
const CHASER_COLOR: Color = Color(0.6, 0.3, 0.9)

## Persigue al jugador en lugar de patrullar. Se marca en la escena de la partida.
@export var is_chaser: bool = false

var _chase: EnemyChase = EnemyChase.new()

@onready var _patrol: EnemyPatrol = EnemyPatrol.new(position.x)
@onready var _placeholder: ColorRect = $Placeholder


func _ready() -> void:
	if is_chaser:
		_placeholder.color = CHASER_COLOR


func advance(delta: float, player_position: Vector2) -> void:
	if is_chaser:
		position = _chase.next_position(position, player_position, delta)
	else:
		_patrol.advance(delta)
		position.x = _patrol.x()


func get_rect() -> Rect2:
	return Rect2(position - SIZE / 2.0, SIZE)
