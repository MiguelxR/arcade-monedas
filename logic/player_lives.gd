class_name PlayerLives
extends RefCounted
## Vidas del jugador durante una partida.

const INITIAL: int = 3

var remaining: int = INITIAL


func take_hit() -> void:
	remaining -= 1


func is_game_over() -> bool:
	return remaining <= 0
