extends GutTest


func test_starts_at_zero() -> void:
	assert_eq(Score.new().points, 0)


func test_each_coin_adds_one_point() -> void:
	var score: Score = Score.new()
	score.add_coin()
	assert_eq(score.points, 1)
	score.add_coin()
	assert_eq(score.points, 2)
