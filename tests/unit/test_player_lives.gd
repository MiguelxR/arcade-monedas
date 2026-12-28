extends GutTest


func test_starts_with_three_lives() -> void:
	var lives: PlayerLives = PlayerLives.new()
	assert_eq(lives.remaining, 3)
	assert_false(lives.is_game_over())


func test_a_hit_takes_one_life() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	assert_eq(lives.remaining, 2)


func test_game_ends_only_when_no_lives_remain() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.take_hit()
	assert_eq(lives.remaining, 1)
	assert_false(lives.is_game_over())
	lives.take_hit()
	assert_eq(lives.remaining, 0)
	assert_true(lives.is_game_over())
