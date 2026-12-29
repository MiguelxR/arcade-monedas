extends GutTest


func test_beating_the_record_updates_it() -> void:
	var high_score: HighScore = HighScore.new(5)
	assert_true(high_score.submit(6))
	assert_eq(high_score.points, 6)


func test_a_tie_does_not_count() -> void:
	var high_score: HighScore = HighScore.new(5)
	assert_false(high_score.submit(5))
	assert_eq(high_score.points, 5)


func test_a_lower_score_does_not_count() -> void:
	var high_score: HighScore = HighScore.new(5)
	assert_false(high_score.submit(4))
	assert_eq(high_score.points, 5)


func test_first_record_needs_one_point() -> void:
	var high_score: HighScore = HighScore.new()
	assert_false(high_score.submit(0))
	assert_eq(high_score.points, 0)
	assert_true(high_score.submit(1))
	assert_eq(high_score.points, 1)
