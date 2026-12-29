class_name HighScoreFile
extends RefCounted
## Lee y escribe el récord en un archivo que contiene solo el número.

const DEFAULT_PATH: String = "user://high_score.txt"


## Si el archivo no existe o está dañado, devuelve 0: equivale a no tener récord.
static func read(path: String) -> int:
	if not FileAccess.file_exists(path):
		return 0
	var text: String = FileAccess.get_file_as_string(path)
	return maxi(text.to_int(), 0) if text.is_valid_int() else 0


## Si no se puede escribir, no avisa: la partida termina igual y ese récord se pierde.
static func write(path: String, points: int) -> void:
	var file: FileAccess = FileAccess.open(path, FileAccess.WRITE)
	if file != null:
		file.store_string(str(points))
