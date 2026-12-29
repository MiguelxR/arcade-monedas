class_name Coin
extends Area2D

signal collected(coin: Coin)

const SIZE: Vector2 = Vector2(8.0, 8.0)


func _ready() -> void:
	area_entered.connect(_on_area_entered)


func get_rect() -> Rect2:
	return Rect2(position - SIZE / 2.0, SIZE)


func _on_area_entered(area: Area2D) -> void:
	if area is Player:
		collected.emit(self)
