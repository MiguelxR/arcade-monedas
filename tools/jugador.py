"""Cómo se juega a este juego: lo usa rendimiento.py. En otro proyecto se escribe de nuevo.

Es GDScript, sin exigir tipos. Juega con el teclado, como una persona, y no decide nada al azar. Busca
lo que ve quien juega o las clases con nombre, nunca los nombres privados de una escena.
reachable() y type_of() son de rendimiento.py.
"""

SCRIPT = """
## Lo que se busca en cada momento: sale en el aviso si no aparece.
const START = "un botón «Jugar» visible"
const PLAYING = "un nodo Player, sin «Fin» a la vista"
const OVER = "un Label visible con el texto «Fin»"

## Lo que se ha buscado durante la partida y no estaba.
var missing = []
## Generadores de azar ya fijados en esta partida.
var fixed = {}
## Vidas de la partida, con las que tenía al empezar.
var lives = {}
## Monedas que siguen ahí después de llegar a ellas: ir otra vez no serviría.
var reached = {}

func is_start(root):
	return _shows(root, "Button", "Jugar")

func is_playing(root):
	return _nodes(root, "Player").size() > 0 and not is_over(root)

func is_over(root):
	return _shows(root, "Label", "Fin")

## Antes de cada partida.
func prepare(root, number):
	seed(number)
	fixed.clear()
	fix_seed(root, number)

## Fija el azar que se alcanza desde un nodo. Recibe cada uno al entrar en la escena, antes de su _ready().
func fix_seed(node, number):
	for object in reachable(node):
		# Fijarlo dos veces repetiría las mismas monedas.
		if object is RandomNumberGenerator and not fixed.has(object.get_instance_id()):
			fixed[object.get_instance_id()] = true
			object.seed = number

## Empieza una partida desde el menú y vuelve a él desde «Fin».
func advance_screen():
	_press(KEY_ENTER, true)
	_press(KEY_ENTER, false)

## Los puntos. Si apenas suben, no ha jugado de verdad.
func progress(root):
	var corner = root.get_visible_rect().size / 4
	for label in _visible(root, "Label"):
		var place = label.get_global_rect().position
		if label.text.is_valid_int() and place.x < corner.x and place.y < corner.y:
			return label.text.to_int()
	missing.append("un Label con los puntos, solo el número, arriba a la izquierda")
	return 0

## Un fotograma: va a por la moneda más cercana, sin esquivar. Los golpes no acaban la partida.
func play(root):
	_restore_lives(root)
	var players = _nodes(root, "Player")
	var coins = _visible(root, "Coin")
	if not players:
		missing.append("un nodo Player")
	if not coins:
		missing.append("un nodo Coin visible")
	if missing:
		return
	var here = players[0].global_position
	var target = here
	for coin in coins:
		var place = coin.global_position
		# Se tocan a 12 píxeles: a menos de 8 ya debería haberse recogido.
		if here.distance_to(place) < 8:
			reached[coin.get_instance_id()] = true
		elif not reached.has(coin.get_instance_id()) and (
				target == here or here.distance_to(place) < here.distance_to(target)):
			target = place
	var direction = target - here
	# Con menos de un píxel de diferencia temblaría sin llegar.
	_hold(KEY_LEFT, direction.x < -1)
	_hold(KEY_RIGHT, direction.x > 1)
	_hold(KEY_UP, direction.y < -1)
	_hold(KEY_DOWN, direction.y > 1)

## Al acabar la partida.
func release():
	lives.clear()
	reached.clear()
	for key in [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN]:
		_hold(key, false)

func _restore_lives(root):
	if not lives:
		for object in reachable(root):
			if type_of(object) == "PlayerLives" and "remaining" in object:
				lives[object] = object.remaining
	if not lives:
		missing.append("un PlayerLives con la variable remaining")
	for object in lives:
		object.remaining = lives[object]

## Los nodos de un tipo, también de una clase con nombre del juego. Si la clase ya no existe, ninguno.
func _nodes(root, type):
	return root.find_children("*", type, true, false)

func _visible(root, type):
	return _nodes(root, type).filter(func(node): return node.is_visible_in_tree())

func _shows(root, type, text):
	return _visible(root, type).any(func(node): return node.text == text)

func _hold(key, pressed):
	if Input.is_key_pressed(key) != pressed:
		_press(key, pressed)

func _press(key, pressed):
	var event = InputEventKey.new()
	event.keycode = key
	event.pressed = pressed
	Input.parse_input_event(event)
"""
