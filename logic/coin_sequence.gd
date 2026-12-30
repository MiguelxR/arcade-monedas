class_name CoinSequence
extends RefCounted
## Orden en que aparecen las monedas de una partida: cada décima es especial.

const SPECIAL_EVERY: int = 10

var _appeared: int = 0


## Cuenta una moneda más y dice si es especial.
func next_is_special() -> bool:
	_appeared += 1
	return _appeared % SPECIAL_EVERY == 0
