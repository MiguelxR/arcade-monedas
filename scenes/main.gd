class_name Main
extends Node2D

const COIN_SCENE: PackedScene = preload("res://scenes/coin.tscn")
const COIN_COUNT: int = 5
const MENU_PATH: String = "res://scenes/menu.tscn"

## Los tests la cambian antes de empezar la partida para no tocar el récord real.
var high_score_path: String = HighScoreFile.DEFAULT_PATH

var _score: Score = Score.new()
var _countdown: Countdown = Countdown.new()
var _lives: PlayerLives = PlayerLives.new()
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()
var _coins: Array[Coin] = []
var _coin_sequence: CoinSequence = CoinSequence.new()
var _is_paused: bool = false

@onready var _player: Player = $Player
@onready var _enemies: Array[Enemy] = [$TopEnemy, $BottomEnemy, $ChasingEnemy]
@onready var _coin_layer: Node2D = $Coins
@onready var _score_label: Label = $ScoreLabel
@onready var _time_label: Label = $TimeLabel
@onready var _lives_label: Label = $LivesLabel
@onready var _end_label: Label = $EndLabel
@onready var _pause_label: Label = $PauseLabel


func _ready() -> void:
	for i: int in COIN_COUNT:
		_spawn_coin()
	_show_score()
	_show_time()
	_show_lives()


func _unhandled_key_input(event: InputEvent) -> void:
	var key: InputEventKey = event as InputEventKey
	if not key.pressed or key.echo:
		return
	if _is_over():
		if key.keycode in [KEY_ENTER, KEY_KP_ENTER]:
			get_tree().change_scene_to_file(MENU_PATH)
	elif key.keycode == KEY_P:
		_toggle_pause()


func _toggle_pause() -> void:
	_is_paused = not _is_paused
	_player.set_physics_process(not _is_paused)
	_pause_label.visible = _is_paused


func _physics_process(delta: float) -> void:
	if _is_paused or _is_over():
		return
	_countdown.advance(delta)
	_lives.advance(delta)
	_show_time()
	_player.visible = _lives.is_player_visible()
	if _is_over():
		_end_game()
		return
	for enemy: Enemy in _enemies:
		enemy.advance(delta, _player.position)
		if enemy.get_rect().intersects(_player.get_rect()):
			hit_player()


func hit_player() -> void:
	if _is_over():
		return
	_lives.take_hit()
	_show_lives()
	_player.visible = _lives.is_player_visible()
	if _lives.is_game_over():
		_end_game()


## Crea una moneda nueva en lugar de mover la recogida: si reapareciera junto al jugador,
## el motor no detectaría un contacto nuevo. Se aplaza porque el motor no permite añadir
## áreas mientras avisa de una colisión.
## También cuenta en pausa: el aviso llega un instante después del contacto y no se repite.
func _on_coin_collected(coin: Coin) -> void:
	if _is_over():
		return
	if coin.is_special:
		_score.add_special_coin()
	else:
		_score.add_coin()
	_show_score()
	_coins.erase(coin)
	coin.queue_free()
	_spawn_coin.call_deferred()


func _spawn_coin() -> void:
	var occupied: Array[Rect2] = [_player.get_rect()]
	for other: Coin in _coins:
		occupied.append(other.get_rect())
	var rect: Rect2 = CoinPlacement.random_free_rect(_rng, get_viewport_rect(), Coin.SIZE, occupied)
	var coin: Coin = COIN_SCENE.instantiate()
	coin.is_special = _coin_sequence.next_is_special()
	coin.position = rect.get_center()
	coin.collected.connect(_on_coin_collected)
	_coins.append(coin)
	_coin_layer.add_child(coin)


func _is_over() -> bool:
	return _countdown.is_over() or _lives.is_game_over()


func _end_game() -> void:
	_player.set_physics_process(false)
	_player.show()
	_end_label.show()
	_save_high_score()


func _save_high_score() -> void:
	var high_score: HighScore = HighScore.new(HighScoreFile.read(high_score_path))
	if high_score.submit(_score.points):
		HighScoreFile.write(high_score_path, high_score.points)


func _show_score() -> void:
	_score_label.text = str(_score.points)


func _show_time() -> void:
	_time_label.text = str(_countdown.seconds_left())


func _show_lives() -> void:
	_lives_label.text = str(_lives.remaining)
