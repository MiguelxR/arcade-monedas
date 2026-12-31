class_name Menu
extends Control

const GAME_PATH: String = "res://scenes/main.tscn"

## Los tests la cambian antes de abrir el menú para no leer el récord real.
var high_score_path: String = HighScoreFile.DEFAULT_PATH

@onready var _play_button: Button = $Items/PlayButton
@onready var _high_score_label: Label = $Items/HighScoreLabel


func _ready() -> void:
	_high_score_label.text = "Récord: %d" % HighScoreFile.read(high_score_path)
	_play_button.pressed.connect(_on_play_pressed)
	_play_button.grab_focus()


func _on_play_pressed() -> void:
	get_tree().change_scene_to_file(GAME_PATH)
