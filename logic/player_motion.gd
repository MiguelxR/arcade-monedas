class_name PlayerMotion
extends RefCounted
## Movimiento del jugador. Sin nodos ni entrada, para poder probarlo sin escena.

const SPEED: float = 80.0


## Nueva posición del centro del jugador, siempre dentro de [param area].
static func next_position(
	current: Vector2, direction: Vector2, delta: float, area: Rect2, half_size: Vector2
) -> Vector2:
	var moved: Vector2 = current + direction.limit_length(1.0) * SPEED * delta
	return moved.clamp(area.position + half_size, area.end - half_size)
