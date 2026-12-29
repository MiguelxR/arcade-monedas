extends GutTest

const SIZE: Vector2 = Vector2(8.0, 8.0)


func test_coin_is_always_fully_inside_the_area() -> void:
	var area: Rect2 = Rect2(10.0, 20.0, 40.0, 30.0)
	var rng: RandomNumberGenerator = _seeded_rng()
	for i: int in 200:
		var coin: Rect2 = CoinPlacement.random_free_rect(rng, area, SIZE, [])
		assert_true(area.encloses(coin), "%s fuera de %s" % [coin, area])


func test_coin_never_overlaps_occupied_space() -> void:
	# Solo queda libre la franja derecha, así que casi todos los intentos chocan.
	var area: Rect2 = Rect2(0.0, 0.0, 60.0, 20.0)
	var occupied: Array[Rect2] = [Rect2(0.0, 0.0, 24.0, 20.0), Rect2(24.0, 0.0, 24.0, 20.0)]
	var rng: RandomNumberGenerator = _seeded_rng()
	for i: int in 200:
		var coin: Rect2 = CoinPlacement.random_free_rect(rng, area, SIZE, occupied)
		for other: Rect2 in occupied:
			assert_false(coin.intersects(other), "%s se solapa con %s" % [coin, other])


func _seeded_rng() -> RandomNumberGenerator:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 1
	return rng
