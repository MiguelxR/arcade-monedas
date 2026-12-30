class_name Score
extends RefCounted
## Puntuación de una partida.

const COIN_POINTS: int = 1
const SPECIAL_COIN_POINTS: int = 5

var points: int = 0


func add_coin() -> void:
	points += COIN_POINTS


func add_special_coin() -> void:
	points += SPECIAL_COIN_POINTS
