# 11: Enemigo que persigue

## Problema y comportamiento esperado

Los dos enemigos que hay hacen siempre el mismo recorrido, y el centro de la pantalla es un sitio
seguro. Con este cambio hay un tercero, morado, que sale de la esquina superior derecha y va siempre
hacia el jugador. Golpea igual que los otros. Empieza lento y acelera, pero nunca alcanza la
velocidad del jugador, que es de 80 píxeles por segundo.

| Segundos de partida | Velocidad | Distancia recorrida al acabar el tramo |
|---|---|---|
| De 0 a 10 | 30 | 300 |
| De 10 a 20 | 38 | 680 |
| De 20 a 30 | 46 | 1140 |
| De 30 a 40 | 54 | 1680 |
| De 40 a 50 | 62 | 2300 |
| De 50 a 60 | 70 | 3000 |

## Criterios de aceptación

Las posiciones son las del centro, en píxeles. Con fotogramas de 1/60 s se admite 1 píxel de
diferencia en la posición y un fotograma en los tiempos.

Persecución, en `tests/unit/test_enemy_chase.gd` (nuevo). En C-1 y C-2 el objetivo está quieto y más
lejos de lo que se puede recorrer en una partida:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Empieza a 30 píxeles por segundo y gana 8 a los 10, 20, 30, 40 y 50 s. En el segundo anterior y en el posterior a cada cambio recorre 30 y 38, 38 y 46, 46 y 54, 54 y 62, y 62 y 70 píxeles | R-39 | `test_speeds_up_every_ten_seconds` |
| C-2 | La distancia no depende del tamaño de los pasos: a los 59,5 s ha recorrido 2965 píxeles, en un solo paso o en pasos de 1/60 s | R-39 | `test_step_size_does_not_change_the_distance` |
| C-3 | En diagonal no va más rápido: desde (0, 0) hacia (300, 400), tras 1 s está en (18, 24) | R-38, R-39 | `test_diagonal_chase_is_not_faster` |
| C-4 | Al llegar al objetivo se queda en él, sin pasarse ni vibrar: a 10 píxeles, tras 1 s está en su misma posición y ahí sigue 1 s después | R-38 | `test_stops_at_the_target` |

En la partida, en `tests/integration/test_chasing_enemy.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-5 | La partida empieza con 3 enemigos. Solo uno es morado: mide 16 × 16, está en (312, 8) y se ve | R-22, R-37 | `test_starts_with_one_purple_enemy` |
| C-6 | Va en línea recta hacia el jugador: con este quieto en (160, 90), al cabo de 1 s está en (285,6, 22,2) y a los 5 s, en (180, 79,2) | R-38, R-39 | `test_goes_straight_to_the_player` |
| C-7 | Si el jugador cambia de sitio, cambia de dirección al momento: con el jugador en (160, 8), al cabo de 1 s está en (282, 8); si entonces el jugador pasa a (282, 172), 1 s después está en (282, 38) | R-38 | `test_follows_the_player_when_it_moves` |
| C-8 | Acelera también en la partida: con el jugador quieto en (8, 172), está en (74,4, 136,2) a los 9 s, en (48, 150,4) a los 10 y en (14,5, 168,5) a los 11 | R-39 | `test_speeds_up_during_the_game` |
| C-9 | Tocarlo quita 1 vida, y seguir tocándolo quita otra al acabar cada invulnerabilidad: con el jugador quieto en (160, 90) desde el principio, quedan 2 vidas a los 5,2 s, 1 a los 6,2 y 0 a los 7,2, cuando se ve «Fin» | R-03, R-04, R-08, R-24 | `test_staying_still_loses_every_life` |
| C-10 | Sigue acercándose mientras el jugador es invulnerable: con un golpe recibido al empezar y el jugador en (160, 90), a los 0,9 s está en (288,2, 20,8) | R-38 | `test_keeps_chasing_an_invulnerable_player` |
| C-11 | Si el perseguidor y un enemigo que patrulla tocan al jugador a la vez, pierde solo 1 vida | R-04, R-08 | `test_two_enemies_at_once_take_one_life` |
| C-12 | Ni las monedas ni los otros enemigos lo frenan: desde (40, 45), encima del enemigo de arriba y con una moneda en (55, 45), va hacia el jugador, que está en (300, 45), y al cabo de 1 s está en (70, 45). La moneda sigue ahí y la puntuación es 0 | R-05, R-38 | `test_nothing_slows_the_chaser_down` |
| C-13 | En pausa no se mueve ni acelera: con el jugador en (8, 172) y una pausa de 20 s a los 5 s de partida, durante ella sigue en (180, 79,2), y a los 10 y 11 s de juego está donde dice C-8 | R-13, R-39 | `test_chaser_stops_while_paused` |
| C-14 | Al terminar la partida se detiene, tanto por tiempo como por vidas, aunque el jugador esté lejos; si se acabó el tiempo, tocarlo ya no quita vidas | R-27 | `test_chaser_stops_when_the_game_ends` |

**Tests existentes: ninguno cambia por dentro, pero sí la preparación de dos archivos.** El
perseguidor alcanza al jugador en unos 5 s y altera los tests de patrulla y de pausa que duran más,
además del que cuenta los enemigos. En `tests/integration/test_enemies.gd` y
`tests/integration/test_pause.gd`, lo que prepara cada partida lo aparta a más de 3000 píxeles, que
es todo lo que puede recorrer, y el primero trabaja solo con los dos que patrullan. Así esos tests
siguen midiendo lo suyo; lo del perseguidor lo demuestran los nuevos.

Se ha comprobado con un prototipo que no se sube: sin ese cambio fallan 6 tests, y con él pasan los
101 que hay en `main`. Los valores de los criterios también están medidos en él.

## Diseño

Los que patrullan y el perseguidor aceleran igual, cada 10 segundos y de golpe; solo cambian la
velocidad inicial y el aumento. Por eso ese cálculo, que hoy está dentro de `logic/enemy_patrol.gd`,
pasa a una clase propia y existe una sola vez:

- `logic/enemy_speed.gd` recibe la velocidad inicial y el aumento, cuenta el tiempo que lleva
  avanzando y dice cuántos píxeles se recorren en cada paso. Si un paso cruza un cambio de velocidad,
  cada parte se recorre a la suya (C-2).
- `logic/enemy_patrol.gd` lo usa con 40 y 12, y conserva los extremos y las vueltas. Los que patrullan
  se mueven como hasta ahora: lo demuestra `tests/unit/test_enemy_patrol.gd`, que no cambia.
- `logic/enemy_chase.gd` lo usa con 30 y 8, y a partir de una posición y un objetivo dice cuál es la
  siguiente, sin pasarse.

`logic/enemy_speed.gd` no necesita tests propios: lo prueban los de la patrulla y los de la
persecución.

El perseguidor es la misma escena `scenes/enemy.tscn` con una marca que se pone en
`scenes/main.tscn`, igual que una moneda especial es una `Coin` marcada. `scenes/enemy.gd` elige según
la marca el color y si usa la patrulla o la persecución.

`scenes/main.gd` lo añade a su lista de enemigos y, al avanzarlos, les pasa la posición del jugador.
El contacto, la pausa y el final ya se aplican a toda la lista. No conoce las clases nuevas: ya usa
10, el máximo que admite `tools/calidad.py`.

El perseguidor se dibuja por encima de los que patrullan y por debajo del jugador y de los textos.

Archivos que se pueden tocar:

- `logic/enemy_speed.gd` (nuevo)
- `logic/enemy_chase.gd` (nuevo)
- `logic/enemy_patrol.gd` (solo para usar `logic/enemy_speed.gd`)
- `scenes/enemy.gd`
- `scenes/main.gd`
- `scenes/main.tscn`
- `tests/unit/test_enemy_chase.gd` (nuevo)
- `tests/integration/test_chasing_enemy.gd` (nuevo)
- `tests/integration/test_enemies.gd` (solo la preparación)
- `tests/integration/test_pause.gd` (solo la preparación)
- `tests/integration/test_lives_display.gd` (solo el comentario que dice que al centro no llega
  ningún enemigo)

## Fuera de alcance

- Que rodee obstáculos, se anticipe al jugador o deje de perseguirlo.
- Que retroceda, se pare o vuelva a su esquina después de un golpe.
- Más de un perseguidor, o que aparezca más tarde.
- Avisar de que acelera, con texto, color o sonido.
- Sprites o animaciones: sigue siendo un cuadrado de color.
- Cambiar cómo se comportan los enemigos que patrullan, el jugador o las monedas.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **La velocidad sube de golpe** a los 10, 20, 30, 40 y 50 s (C-1), como la de los que patrullan.
2. **Los 10 segundos son de juego**: la pausa no cuenta (C-13).
3. **El golpe no lo aparta.** Sigue hacia el jugador hasta quedar justo encima (C-4, C-9), y para no
   perder otra vida hay que alejarse durante el segundo de invulnerabilidad.
4. **Dos enemigos a la vez son un solo golpe** (C-11), porque el primero ya hace invulnerable al
   jugador.
5. **El morado es `Color(0.6, 0.3, 0.9)`**, que se distingue del rojo, del azul del jugador y del rosa
   de la moneda especial. R-37 no fija el tono.
6. **Al empezar queda detrás del tiempo restante**, porque R-19 y R-37 los ponen en la misma esquina.
   En una captura, el «60» se lee bien sobre el morado.

Riesgo: el centro deja de ser seguro. Quien no toque ninguna tecla pierde las 3 vidas en 7,2 s (C-9);
hasta ahora llegaba al final de la partida.

Riesgo: una moneda puede aparecer justo donde está el perseguidor, porque R-06 solo excluye al
jugador y a las demás monedas. Ya pasa con los enemigos que patrullan.
