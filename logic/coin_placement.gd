class_name CoinPlacement
extends RefCounted
## Elige dónde aparece una moneda. Sin nodos, para poder probarlo sin escena.


## Rectángulo al azar dentro de [param area] que no toca ninguno de [param occupied].
## Repite hasta encontrar hueco, así que [param area] debe tener espacio libre.
static func random_free_rect(
	rng: RandomNumberGenerator, area: Rect2, size: Vector2, occupied: Array[Rect2]
) -> Rect2:
	var last: Vector2 = area.end - size
	while true:
		var corner: Vector2 = Vector2(
			rng.randf_range(area.position.x, last.x), rng.randf_range(area.position.y, last.y)
		)
		var candidate: Rect2 = Rect2(corner.floor(), size)
		if not _touches_any(candidate, occupied):
			return candidate
	return Rect2()


static func _touches_any(candidate: Rect2, occupied: Array[Rect2]) -> bool:
	for other: Rect2 in occupied:
		if candidate.intersects(other, true):
			return true
	return false
