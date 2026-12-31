class_name EnemySpeed
extends RefCounted
## Velocidad de un enemigo, que sube de golpe cada 10 segundos de juego.

const SECONDS_PER_GAIN: float = 10.0

var _start_speed: float
var _gain: float
var _elapsed: float = 0.0


func _init(start_speed: float, gain: float) -> void:
	_start_speed = start_speed
	_gain = gain


## Devuelve los píxeles que se recorren en el paso. Si cruza una subida de velocidad, recorre
## cada parte a la suya.
func advance(delta: float) -> float:
	var distance: float = 0.0
	var remaining: float = delta
	while remaining > 0.0:
		var gains: int = floori(_elapsed / SECONDS_PER_GAIN)
		var step: float = minf(remaining, (gains + 1) * SECONDS_PER_GAIN - _elapsed)
		distance += (_start_speed + gains * _gain) * step
		_elapsed += step
		remaining -= step
	return distance
