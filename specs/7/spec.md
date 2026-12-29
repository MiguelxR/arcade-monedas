# 7: Pausa

## Problema y comportamiento esperado

La partida no se puede detener: quien se levanta un momento pierde tiempo o vidas. Con este cambio,
la tecla P la pausa y la reanuda. En pausa se ve «Pausa» en el centro y todo queda como estaba: el
tiempo, los enemigos, el jugador, su invulnerabilidad y su parpadeo. Al reanudar, la partida sigue
desde ese mismo punto.

## Criterios de aceptación

Todos los tests van en `tests/integration/test_pause.gd` (nuevo). Las posiciones son las del centro,
en píxeles, y se admite 1 píxel de diferencia en las de los enemigos.

La tecla y el texto:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Al empezar no se ve «Pausa». Con P aparece, centrado en (160, 90), y con otra P desaparece | R-25 | `test_p_shows_and_hides_the_pause_text` |
| C-2 | En pausa se siguen viendo la puntuación, el tiempo y las vidas, con los mismos valores | R-13, R-18, R-19, R-30 | `test_score_time_and_lives_stay_visible` |
| C-3 | Mantener P pulsada cuenta como una sola pulsación: la partida sigue en pausa | R-25 | `test_holding_p_pauses_only_once` |
| C-4 | Con la partida terminada, por tiempo o por vidas, P no hace nada: se ve «Fin», no «Pausa», y el jugador sigue quieto | R-20, R-25 | `test_p_does_nothing_after_the_end` |

Lo que se detiene:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-5 | Si se pausa a los 10,5 s, el reloj marca «50» tras 100 s en pausa. Al reanudar, 1 s después marca «49» | R-13 | `test_time_stops_while_paused` |
| C-6 | Si se pausa al cabo de 1 s, los enemigos siguen en (80, 45) y (240, 135) tras 5 s en pausa. Al reanudar, 1 s después están en (120, 45) y (200, 135) | R-13 | `test_enemies_stop_while_paused` |
| C-7 | En pausa, las flechas no mueven al jugador. Si al reanudar sigue pulsada una, se mueve | R-13 | `test_player_stops_while_paused` |
| C-8 | La invulnerabilidad no se gasta: con una pausa de 5 s a los 0,5 s de un golpe, otro a los 0,9 s de juego no quita vida y otro a los 1,1 s, sí | R-08, R-13 | `test_invulnerability_stops_while_paused` |
| C-9 | El parpadeo se detiene: si se pausa a los 0,05 s de un golpe, el jugador sigue oculto toda la pausa; si se pausa a los 0,15 s, sigue visible. Al reanudar, 0,1 s después cambia | R-13, R-21 | `test_blinking_stops_while_paused` |
| C-10 | Una moneda que el jugador alcanza justo al pausar no se pierde: suma 1 punto y aparece otra | R-05, R-06, R-13 | `test_coin_reached_when_pausing_still_counts` |

Ningún test existente deja de ser válido: ninguno pulsa P y, sin pausa, la partida no cambia.

## Diseño

`scenes/main.gd` ya coordina todo lo que avanza, así que también guarda si la partida está en pausa.
Recibe la tecla P, ignora las repeticiones por mantenerla pulsada y no hace nada si la partida ha
terminado. En pausa no avanza el tiempo, la invulnerabilidad ni los enemigos, y detiene el
movimiento del jugador igual que hace al terminar la partida. El parpadeo depende de la
invulnerabilidad y se detiene con ella.

No hay clase nueva en `logic/`: la pausa es un sí o no, y las reglas que ya viven allí no cambian,
solo dejan de avanzar. Tampoco se usa la pausa del motor (`get_tree().paused`): detendría también el
nodo que debe escuchar P y los propios tests.

El motor avisa de que el jugador toca una moneda un instante después del contacto, y solo una vez.
Si `main.gd` ignorase ese aviso en pausa, la moneda se quedaría bajo el jugador sin recogerse; por
eso lo atiende (C-10).

`scenes/main.tscn` añade el texto «Pausa», oculto al empezar, con el tamaño y el borde negro de
«Fin». La tecla se lee directamente, sin añadir una acción a `project.godot`.

Archivos que se pueden tocar:

- `scenes/main.gd`
- `scenes/main.tscn`
- `tests/integration/test_pause.gd` (nuevo)
- `tests/integration/test_pause.gd.uid`, que genera Godot

## Fuera de alcance

- Pausar al cambiar de ventana o minimizar el juego: solo pausa la tecla P.
- Pausar con Esc, con un mando o con un botón en pantalla.
- Un menú de pausa, con opciones como reiniciar o salir. El menú de inicio es la issue 10.
- Cambiar la tecla P por otra.
- Oscurecer u ocultar el juego durante la pausa.
- Una cuenta atrás antes de reanudar.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **Mantener P pulsada no alterna la pausa** (C-3). Hay que soltarla y volver a pulsarla.
2. **La moneda alcanzada justo al pausar cuenta** (C-10). El punto puede aparecer con «Pausa» ya en
   pantalla, porque el contacto es anterior a la pausa.
3. **Una flecha pulsada al reanudar mueve al jugador** (C-7), aunque se pulsara durante la pausa.
4. **«Pausa» se ve igual que «Fin»**: mismo sitio, tamaño y borde. Nunca coinciden en pantalla.

Consecuencia de R-13: en pausa se ve toda la pantalla, así que se puede pausar para pensar el
siguiente movimiento. No hay límite de pausas ni de duración.
