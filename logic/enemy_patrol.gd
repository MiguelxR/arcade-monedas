class_name EnemyPatrol
extends RefCounted
## Recorrido horizontal de un enemigo, de ida y vuelta entre dos extremos.

const LEFT: float = 40.0
const RIGHT: float = 280.0
const START_SPEED: float = 40.0
const SPEED_GAIN: float = START_SPEED * 0.3
const SECONDS_PER_GAIN: float = 10.0

## Distancia recorrida desde el extremo izquierdo, sin descontar las vueltas.
var _travelled: float
var _elapsed: float = 0.0


func _init(start_x: float) -> void:
	_travelled = start_x - LEFT


## Si el paso cruza una subida de velocidad, recorre cada parte a la suya.
func advance(delta: float) -> void:
	var remaining: float = delta
	while remaining > 0.0:
		var gains: int = floori(_elapsed / SECONDS_PER_GAIN)
		var step: float = minf(remaining, (gains + 1) * SECONDS_PER_GAIN - _elapsed)
		_travelled += (START_SPEED + gains * SPEED_GAIN) * step
		_elapsed += step
		remaining -= step


func x() -> float:
	return LEFT + pingpong(_travelled, RIGHT - LEFT)
