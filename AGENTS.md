# Arcade de monedas

Juego de una pantalla en Godot 4.7.2 y GDScript. El jugador recoge monedas y esquiva
enemigos durante 60 segundos. Lo mantiene una sola persona, que revisa cada PR: los cambios
pequeños y fáciles de leer valen más que los completos.

## Validar

    python tools/check.py

También comprueba la calidad del código. Si salta un límite, reparte el código: nunca subas el límite,
apagues el aviso ni añadas excepciones.

Al final juega partidas largas con `tools/rendimiento.py` y falla si los nodos, los objetos, las
listas o los textos crecen, o si un fotograma tarda demasiado. Quien juega es `tools/jugador.py`, que
busca el botón «Jugar», los puntos, «Fin» y las clases `Player`, `Coin` y `PlayerLives`: si tu cambio le
impide jugar, explícalo en la PR; no lo adaptes en una tarea del juego.

El CI ejecuta lo mismo y, además, `tools/check_pr.py`, que compara la PR con su especificación
de `main`. Un cambio está terminado cuando pasan los dos. Una PR sin especificación queda en rojo
hasta que el mantenedor la acepta: dilo al entregarla y no intentes ponerla en verde.

Una PR que cambie algo que no sea `docs/`, `README.md` o una especificación necesita además un informe de
`/verificar` sin bloqueos sobre su último commit, y cada commit nuevo pide otro: también si solo cambia
`tools/`, `.github/`, una skill o este archivo. Responde también por la mantenibilidad, con los criterios
M-N que muestra `python tools/veredicto.py -h`. Una PR con una especificación necesita, en las mismas
condiciones, un informe de `/revisar`; con las dos cosas, los dos. Lo decide `tools/verificado.py`, y solo
valen los informes que publica la App `miguelxr-verificador`: no lo hagas en la sesión que ha escrito la PR.

Si una PR de herramientas nace de un encargo, copia en su descripción, en una sección `## Encargo`, la tabla
de criterios del encargo (`| C-N | … |`) sin cambiarla: `/verificar` responde por cada uno. Que un criterio
acabe en `(sin test: <motivo>)` lo decide el encargo: no añadas esa marca.

Las reglas de una issue y su especificación van en la misma PR: `/definir` la abre, en rojo, y
`/especificar` la completa. Con el CI en verde, salvo `verificado`, `/revisar` la comprueba en otra
sesión, y después la aprueba el mantenedor.

`gh pr edit` falla con el token de `miguelxr-agente`. Para cambiar la descripción de una PR, escríbela
entera en un archivo y ejecuta:

    gh api -X PATCH "repos/{owner}/{repo}/pulls/<número>" -F body=@<archivo> --jq .html_url

## Dónde va cada cosa

- `logic/`: reglas del juego, para poder probarlas solas.
- `scenes/`: escenas y scripts que conectan nodos con `logic/`.
- `tests/unit/` prueba `logic/`; `tests/integration/` prueba escenas.
- `docs/domain-rules.md`: reglas del juego. Es la fuente de verdad.
- `specs/<issue>/spec.md`: especificaciones aprobadas.

## Probar este proyecto

- Godot puede terminar con código 0 aunque un script no compile o falle: comprueba también que la
  salida no tenga errores. `check.py`, `capturar.py`, `mutar.py`, `probar.py` y `rendimiento.py` ya lo
  hacen.
- En los tests de escenas, fija todas las posiciones. Las aleatorias pasaron en local y fallaron
  en el CI, y Godot cuenta como contacto que dos áreas se toquen por el borde.
- El comportamiento se prueba en la escena, con fotogramas de 1/60 s.
- Si cambia algo visible, captura la escena con `tools/capturar.py` (`-h` trae ejemplos) y mira la
  imagen. Los tests no vieron un texto ilegible.
- Para dar a probar una regla, escribe las alternativas en un archivo fuera del repositorio y lanza
  `tools/probar.py` (`-h` trae el formato) en segundo plano: jugar puede llevar minutos. Abre primero
  el juego como está. Termina al cerrar las ventanas; si detienes el comando, pueden quedar abiertas.

## Límites

- Las reglas del juego las decide el mantenedor. Si falta una, está marcada como
  «Por confirmar» o se contradice con la tarea, pregunta en lugar de elegir un valor.
- Si un test existente falla, corrige el código, no el test, salvo que la especificación lo nombre.
- `.github/`, `tools/`, `addons/` y la configuración de avisos de `project.godot` quedan
  fuera de las tareas del juego: son los controles que validan tu trabajo.
- `assets/` contiene arte hecho a mano. Usa `ColorRect` como marcador si falta un sprite.
- `user://` guarda el récord real y se comparte entre worktrees. `check.py`, `capturar.py`,
  `mutar.py`, `probar.py` y `rendimiento.py` usan una carpeta temporal; si ejecutas Godot de otra
  forma, define antes `APPDATA` (en Linux, `XDG_DATA_HOME`) con una tuya.
- Un test que termina una partida con puntos cambia antes la ruta del récord: GUT desde el editor
  escribe en la real, y `check.py` no detecta ese descuido.

Si algo te impide terminar (una herramienta, un permiso, una regla ausente), explícalo en la
issue o la PR en lugar de rodearlo.
