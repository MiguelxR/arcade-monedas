class_name EnemyChase
extends RefCounted
## Persecución en línea recta: decide dónde está el enemigo tras cada paso.

const START_SPEED: float = 30.0
const SPEED_GAIN: float = 8.0

var _speed: EnemySpeed = EnemySpeed.new(START_SPEED, SPEED_GAIN)


## Si el objetivo queda más cerca de lo que se recorre en el paso, se queda en él.
func next_position(current: Vector2, target: Vector2, delta: float) -> Vector2:
	return current.move_toward(target, _speed.advance(delta))
