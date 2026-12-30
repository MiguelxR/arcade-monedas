extends GutTest


func test_starts_at_zero() -> void:
	assert_eq(Score.new().points, 0)


func test_each_coin_adds_one_point() -> void:
	var score: Score = Score.new()
	score.add_coin()
	assert_eq(score.points, 1)
	score.add_coin()
	assert_eq(score.points, 2)


func test_a_special_coin_adds_five_points() -> void:
	var score: Score = Score.new()
	score.add_coin()
	score.add_special_coin()
	assert_eq(score.points, 6)
	score.add_coin()
	assert_eq(score.points, 7)
