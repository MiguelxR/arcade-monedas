extends GutTest

const STEP: float = 1.0 / 60.0
# Un píxel de diferencia, lo que admite la especificación.
const MARGIN: float = 1.0
# Más lejos de lo que se puede recorrer en una partida.
const FAR_AWAY: Vector2 = Vector2(10000.0, 0.0)

var _chase: EnemyChase
var _position: Vector2


func before_each() -> void:
	_chase = EnemyChase.new()
	_position = Vector2.ZERO


func test_speeds_up_every_ten_seconds() -> void:
	var speeds: Array[float] = [30.0, 38.0, 46.0, 54.0, 62.0, 70.0]
	_chase_seconds(FAR_AWAY, 9)
	for i: int in 5:
		assert_almost_eq(_distance_in_a_second(), speeds[i], MARGIN)
		assert_almost_eq(_distance_in_a_second(), speeds[i + 1], MARGIN)
		_chase_seconds(FAR_AWAY, 8)


func test_step_size_does_not_change_the_distance() -> void:
	var one_step: Vector2 = _chase.next_position(Vector2.ZERO, FAR_AWAY, 59.5)
	assert_almost_eq(one_step.x, 2965.0, MARGIN)
	_chase = EnemyChase.new()
	for i: int in 3570:
		_position = _chase.next_position(_position, FAR_AWAY, STEP)
	assert_almost_eq(_position.x, 2965.0, MARGIN)


func test_diagonal_chase_is_not_faster() -> void:
	_chase_seconds(Vector2(300.0, 400.0), 1)
	assert_almost_eq(_position, Vector2(18.0, 24.0), Vector2(MARGIN, MARGIN))


func test_stops_at_the_target() -> void:
	var target: Vector2 = Vector2(10.0, 0.0)
	# En pasos de 1/60 s llega justo, aunque no frenara. En uno de 1 s se pasaría 20 píxeles.
	assert_eq(_chase.next_position(Vector2.ZERO, target, 1.0), target)
	_chase_seconds(target, 1)
	assert_eq(_position, target)
	# Se mira en cada paso: si vibrara, podría acabar el segundo en el objetivo.
	for i: int in 60:
		_position = _chase.next_position(_position, target, STEP)
		assert_eq(_position, target)


func _distance_in_a_second() -> float:
	var start: Vector2 = _position
	_chase_seconds(FAR_AWAY, 1)
	return start.distance_to(_position)


func _chase_seconds(target: Vector2, seconds: int) -> void:
	for i: int in seconds * 60:
		_position = _chase.next_position(_position, target, STEP)
