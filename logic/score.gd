class_name Score
extends RefCounted
## Puntuación de una partida.

const COIN_POINTS: int = 1

var points: int = 0


func add_coin() -> void:
	points += COIN_POINTS
