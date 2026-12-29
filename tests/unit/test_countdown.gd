extends GutTest


func test_starts_at_sixty_seconds() -> void:
	var countdown: Countdown = Countdown.new()
	assert_eq(countdown.seconds_left(), 60)
	assert_false(countdown.is_over())


func test_shows_seconds_rounded_up() -> void:
	var countdown: Countdown = Countdown.new()
	countdown.advance(0.5)
	assert_eq(countdown.seconds_left(), 60)
	countdown.advance(0.5)
	assert_eq(countdown.seconds_left(), 59)


func test_shows_zero_only_when_it_is_over() -> void:
	var countdown: Countdown = Countdown.new()
	countdown.advance(59.75)
	assert_eq(countdown.seconds_left(), 1)
	assert_false(countdown.is_over())
	countdown.advance(0.25)
	assert_eq(countdown.seconds_left(), 0)
	assert_true(countdown.is_over())


func test_never_goes_below_zero() -> void:
	var countdown: Countdown = Countdown.new()
	countdown.advance(75.0)
	assert_eq(countdown.seconds_left(), 0)
	assert_true(countdown.is_over())
