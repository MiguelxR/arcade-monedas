extends GutTest


func test_only_every_tenth_coin_is_special() -> void:
	var sequence: CoinSequence = CoinSequence.new()
	var special: Array[int] = []
	for number: int in range(1, 31):
		if sequence.next_is_special():
			special.append(number)
	assert_eq(special, [10, 20, 30] as Array[int])
