class_name Coin
extends Area2D

signal collected(coin: Coin)

const SIZE: Vector2 = Vector2(8.0, 8.0)
const SPECIAL_COLOR: Color = Color(1, 0.4, 0.8)

## Se decide antes de añadir la moneda a la escena.
var is_special: bool = false

@onready var _placeholder: ColorRect = $Placeholder


func _ready() -> void:
	area_entered.connect(_on_area_entered)
	if is_special:
		_placeholder.color = SPECIAL_COLOR


func get_rect() -> Rect2:
	return Rect2(position - SIZE / 2.0, SIZE)


func _on_area_entered(area: Area2D) -> void:
	if area is Player:
		collected.emit(self)
