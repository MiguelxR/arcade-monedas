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
	lives.advance(1.0)
	lives.take_hit()
	assert_eq(lives.remaining, 1)
	assert_false(lives.is_game_over())
	lives.advance(1.0)
	lives.take_hit()
	assert_eq(lives.remaining, 0)
	assert_true(lives.is_game_over())


func test_hits_within_a_second_take_one_life() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.take_hit()
	lives.advance(0.75)
	lives.take_hit()
	assert_eq(lives.remaining, 2)


func test_hits_more_than_a_second_apart_take_two_lives() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.advance(1.25)
	lives.take_hit()
	assert_eq(lives.remaining, 1)


func test_hit_exactly_one_second_later_takes_a_life() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.advance(1.0)
	lives.take_hit()
	assert_eq(lives.remaining, 1)


func test_ignored_hit_does_not_extend_invulnerability() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.advance(0.75)
	lives.take_hit()
	lives.advance(0.5)
	lives.take_hit()
	assert_eq(lives.remaining, 1)


func test_each_lost_life_gives_a_full_second() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.advance(1.25)
	lives.take_hit()
	lives.advance(0.75)
	lives.take_hit()
	assert_eq(lives.remaining, 1)


func test_blink_alternates_every_tenth_of_a_second() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.advance(0.05)
	for i: int in 10:
		assert_eq(lives.is_player_visible(), i % 2 == 1, "tramo %d" % i)
		lives.advance(0.1)


func test_ignored_hit_does_not_restart_the_blink() -> void:
	var lives: PlayerLives = PlayerLives.new()
	lives.take_hit()
	lives.advance(0.15)
	lives.take_hit()
	assert_true(lives.is_player_visible())
	lives.advance(0.1)
	assert_false(lives.is_player_visible())
