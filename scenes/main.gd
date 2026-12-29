class_name Main
extends Node2D

const COIN_SCENE: PackedScene = preload("res://scenes/coin.tscn")
const COIN_COUNT: int = 5

var _score: Score = Score.new()
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _coins: Array[Coin] = []

@onready var _player: Player = $Player
@onready var _coin_layer: Node2D = $Coins
@onready var _score_label: Label = $ScoreLabel


func _ready() -> void:
	for i: int in COIN_COUNT:
		var coin: Coin = COIN_SCENE.instantiate()
		coin.collected.connect(_on_coin_collected)
		_place(coin)
		_coins.append(coin)
		_coin_layer.add_child(coin)
	_show_score()


## La moneda recogida se reutiliza: cambia de sitio y hace de moneda nueva.
func _on_coin_collected(coin: Coin) -> void:
	_score.add_coin()
	_show_score()
	_place(coin)


func _place(coin: Coin) -> void:
	var occupied: Array[Rect2] = [_player.get_rect()]
	for other: Coin in _coins:
		if other != coin:
			occupied.append(other.get_rect())
	var rect: Rect2 = CoinPlacement.random_free_rect(_rng, get_viewport_rect(), Coin.SIZE, occupied)
	coin.position = rect.get_center()


func _show_score() -> void:
	_score_label.text = str(_score.points)
