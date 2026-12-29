class_name EnemyPatrol
extends RefCounted
## Recorrido horizontal de un enemigo, de ida y vuelta entre dos extremos.

const LEFT: float = 40.0
const RIGHT: float = 280.0
const SPEED: float = 40.0

## Distancia recorrida desde el extremo izquierdo, sin descontar las vueltas.
var _travelled: float


func _init(start_x: float) -> void:
	_travelled = start_x - LEFT


func advance(delta: float) -> void:
	_travelled += SPEED * delta


func x() -> float:
	return LEFT + pingpong(_travelled, RIGHT - LEFT)
