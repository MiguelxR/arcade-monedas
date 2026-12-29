class_name HighScore
extends RefCounted
## Mejor puntuación conseguida hasta ahora. Sin récord previo vale 0.

var points: int


func _init(saved_points: int = 0) -> void:
	points = saved_points


## Devuelve si la puntuación supera el récord. Un empate no cuenta.
func submit(new_points: int) -> bool:
	if new_points <= points:
		return false
	points = new_points
	return true
