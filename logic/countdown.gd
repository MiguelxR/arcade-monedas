class_name Countdown
extends RefCounted
## Tiempo que le queda a una partida.

const DURATION: float = 60.0

var _remaining: float = DURATION


func advance(delta: float) -> void:
	_remaining = maxf(_remaining - delta, 0.0)


## Redondea hacia arriba, así que solo vale 0 cuando la partida ha terminado.
func seconds_left() -> int:
	return ceili(_remaining)


func is_over() -> bool:
	return _remaining <= 0.0
