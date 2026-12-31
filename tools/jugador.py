"""Cómo se juega a este juego: lo usa rendimiento.py. En otro proyecto se escribe de nuevo.

Es GDScript, sin exigir tipos. Juega con el teclado, como una persona, y no decide nada al azar.
"""

SCRIPT = """
## Fija el azar de la partida. Recibe cada nodo al entrar en la escena, antes de su _ready().
func fix_seed(node, number):
	if node is Main:
		node._rng.seed = number

## La pantalla desde la que se empieza.
func is_start(scene):
	return scene is Menu

func is_playing(scene):
	return scene is Main and not scene._is_over()

## Empieza una partida desde el menú y vuelve a él desde «Fin».
func advance_screen():
	_press(KEY_ENTER, true)
	_press(KEY_ENTER, false)

## Cuánto ha conseguido. Si acaba en 0, no ha jugado de verdad.
func progress(scene):
	return scene._score.points

## Un fotograma: va a por la moneda más cercana y se aparta del enemigo que tenga al lado.
func play(scene):
	var here = scene._player.position
	var target = here
	for coin in scene._coins:
		if target == here or here.distance_to(coin.position) < here.distance_to(target):
			target = coin.position
	var direction = target - here
	for enemy in scene._enemies:
		if enemy.get_rect().grow(14).intersects(scene._player.get_rect()):
			direction = here - enemy.position
	# Con menos de un píxel de diferencia temblaría sin llegar.
	_hold(KEY_LEFT, direction.x < -1)
	_hold(KEY_RIGHT, direction.x > 1)
	_hold(KEY_UP, direction.y < -1)
	_hold(KEY_DOWN, direction.y > 1)

func release():
	for key in [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN]:
		_hold(key, false)

func _hold(key, pressed):
	if Input.is_key_pressed(key) != pressed:
		_press(key, pressed)

func _press(key, pressed):
	var event = InputEventKey.new()
	event.keycode = key
	event.pressed = pressed
	Input.parse_input_event(event)
"""
