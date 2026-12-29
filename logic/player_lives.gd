class_name PlayerLives
extends RefCounted
## Vidas del jugador durante una partida, con la invulnerabilidad que sigue a cada golpe.

const INITIAL: int = 3
const INVULNERABLE_TIME: float = 1.0
const BLINK_TIME: float = 0.1

var remaining: int = INITIAL

var _invulnerable_left: float = 0.0


func advance(delta: float) -> void:
	_invulnerable_left = maxf(_invulnerable_left - delta, 0.0)


func take_hit() -> void:
	if _invulnerable_left > 0.0:
		return
	remaining -= 1
	_invulnerable_left = INVULNERABLE_TIME


func is_game_over() -> bool:
	return remaining <= 0


## Mientras es invulnerable alterna tramos ocultos y visibles, empezando por uno oculto.
func is_player_visible() -> bool:
	if _invulnerable_left <= 0.0:
		return true
	var elapsed: float = INVULNERABLE_TIME - _invulnerable_left
	return floori(elapsed / BLINK_TIME) % 2 == 1
