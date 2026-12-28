extends GutTest

const AREA: Rect2 = Rect2(0.0, 0.0, 320.0, 180.0)
const HALF: Vector2 = Vector2(8.0, 8.0)


func test_moves_at_configured_speed() -> void:
	var result: Vector2 = PlayerMotion.next_position(
		Vector2(100.0, 90.0), Vector2.RIGHT, 0.5, AREA, HALF
	)
	assert_eq(result, Vector2(141.0, 90.0))


func test_diagonal_is_not_faster() -> void:
	var start: Vector2 = Vector2(100.0, 90.0)
	var result: Vector2 = PlayerMotion.next_position(start, Vector2(1.0, 1.0), 0.5, AREA, HALF)
	assert_almost_eq(start.distance_to(result), 40.0, 0.01)


func test_stays_inside_the_area() -> void:
	var start: Vector2 = Vector2(160.0, 90.0)
	assert_eq(
		PlayerMotion.next_position(start, Vector2(-1.0, -1.0), 10.0, AREA, HALF), Vector2(8.0, 8.0)
	)
	assert_eq(
		PlayerMotion.next_position(start, Vector2(1.0, 1.0), 10.0, AREA, HALF),
		Vector2(312.0, 172.0)
	)
