extends GutTest

const STEP: float = 1.0 / 60.0
# Un píxel de diferencia, lo que admite la especificación.
const MARGIN: float = 1.0


func test_moves_forty_pixels_per_second() -> void:
	var patrol: EnemyPatrol = EnemyPatrol.new(40.0)
	assert_eq(patrol.x(), 40.0)
	_advance_seconds(patrol, 1)
	assert_almost_eq(patrol.x(), 80.0, MARGIN)


func test_turns_at_the_right_end() -> void:
	var patrol: EnemyPatrol = EnemyPatrol.new(40.0)
	_advance_seconds(patrol, 6)
	assert_almost_eq(patrol.x(), 280.0, MARGIN)
	_advance_seconds(patrol, 1)
	assert_almost_eq(patrol.x(), 240.0, MARGIN)


func test_turns_at_the_left_end() -> void:
	var patrol: EnemyPatrol = EnemyPatrol.new(40.0)
	_advance_seconds(patrol, 12)
	assert_almost_eq(patrol.x(), 64.0, MARGIN)
	_advance_seconds(patrol, 1)
	assert_almost_eq(patrol.x(), 116.0, MARGIN)


func test_can_start_at_the_right_end() -> void:
	var patrol: EnemyPatrol = EnemyPatrol.new(280.0)
	assert_eq(patrol.x(), 280.0)
	_advance_seconds(patrol, 1)
	assert_almost_eq(patrol.x(), 240.0, MARGIN)
	_advance_seconds(patrol, 5)
	assert_almost_eq(patrol.x(), 40.0, MARGIN)
	_advance_seconds(patrol, 1)
	assert_almost_eq(patrol.x(), 80.0, MARGIN)


func test_speeds_up_at_ten_seconds() -> void:
	_assert_positions_from(9, [160.0, 120.0, 68.0])


func test_speeds_up_at_twenty_seconds() -> void:
	_assert_positions_from(19, [132.0, 80.0, 64.0])


func test_speeds_up_at_thirty_seconds() -> void:
	_assert_positions_from(29, [96.0, 160.0, 236.0])


func test_speeds_up_at_forty_seconds() -> void:
	_assert_positions_from(39, [196.0, 120.0, 48.0, 136.0])


func test_speeds_up_at_fifty_seconds() -> void:
	_assert_positions_from(49, [272.0, 200.0, 100.0])


func test_step_size_does_not_change_the_patrol() -> void:
	var one_step: EnemyPatrol = EnemyPatrol.new(40.0)
	one_step.advance(59.5)
	assert_almost_eq(one_step.x(), 210.0, MARGIN)
	var small_steps: EnemyPatrol = EnemyPatrol.new(40.0)
	var lowest: float = small_steps.x()
	var highest: float = small_steps.x()
	for i: int in 3570:
		small_steps.advance(STEP)
		lowest = minf(lowest, small_steps.x())
		highest = maxf(highest, small_steps.x())
	assert_almost_eq(small_steps.x(), 210.0, MARGIN)
	assert_between(lowest, 40.0, 41.0)
	assert_between(highest, 279.0, 280.0)


## Comprueba la posición en ese segundo y en los siguientes, una por segundo.
func _assert_positions_from(second: int, expected: Array[float]) -> void:
	var patrol: EnemyPatrol = EnemyPatrol.new(40.0)
	_advance_seconds(patrol, second)
	for x: float in expected:
		assert_almost_eq(patrol.x(), x, MARGIN)
		_advance_seconds(patrol, 1)


func _advance_seconds(patrol: EnemyPatrol, seconds: int) -> void:
	for i: int in seconds * 60:
		patrol.advance(STEP)
