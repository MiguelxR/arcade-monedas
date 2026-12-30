# Arcade de monedas

Juego de una pantalla en Godot 4.7.2 y GDScript. El jugador recoge monedas y esquiva
enemigos durante 60 segundos. Lo mantiene una sola persona, que revisa cada PR: los cambios
pequeños y fáciles de leer valen más que los completos.

## Validar

    python tools/check.py

El CI ejecuta lo mismo y, además, `tools/check_pr.py`, que compara la PR con su especificación
de `main`. Un cambio está terminado cuando pasan los dos. Una PR sin especificación queda en rojo
hasta que el mantenedor la acepta: dilo al entregarla y no intentes ponerla en verde.

## Dónde va cada cosa

- `logic/`: reglas del juego, para poder probarlas solas.
- `scenes/`: escenas y scripts que conectan nodos con `logic/`.
- `tests/unit/` prueba `logic/`; `tests/integration/` prueba escenas.
- `docs/domain-rules.md`: reglas del juego. Es la fuente de verdad.
- `specs/<issue>/spec.md`: especificaciones aprobadas.

## Límites

- Las reglas del juego las decide el mantenedor. Si falta una, está marcada como
  «Por confirmar» o se contradice con la tarea, pregunta en lugar de elegir un valor.
- Si un test existente falla, corrige el código. Cambia el test solo si la especificación
  cambia ese comportamiento, y dilo en la PR.
- `.github/`, `tools/`, `addons/` y la configuración de avisos de `project.godot` quedan
  fuera de las tareas del juego: son los controles que validan tu trabajo.
- `assets/` contiene arte hecho a mano. Usa `ColorRect` como marcador si falta un sprite.
- `user://` guarda el récord real y se comparte entre worktrees. `check.py` usa una carpeta temporal;
  si ejecutas Godot de otra forma, define antes `APPDATA` (en Linux, `XDG_DATA_HOME`) con una tuya.
- Un test que termina una partida con puntos cambia antes la ruta del récord: GUT desde el editor
  escribe en la real, y `check.py` no detecta ese descuido.
- Incluye en el commit los archivos `.uid` que genera Godot; `.godot/` no.

Si algo te impide terminar (una herramienta, un permiso, una regla ausente), explícalo en la
issue o la PR en lugar de rodearlo.
