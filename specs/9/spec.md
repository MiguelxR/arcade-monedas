# 9: Dificultad creciente

## Problema y comportamiento esperado

La partida es igual de difícil al principio que al final. Con este cambio, los dos enemigos aceleran
cada 10 segundos: empiezan a 40 píxeles por segundo y ganan 12, el 30 % de esa velocidad, a los 10,
20, 30, 40 y 50 segundos. Su recorrido no cambia.

| Segundos de partida | Velocidad | Respecto a la inicial |
|---|---|---|
| De 0 a 10 | 40 | 1 |
| De 10 a 20 | 52 | 1,3 |
| De 20 a 30 | 64 | 1,6 |
| De 30 a 40 | 76 | 1,9 |
| De 40 a 50 | 88 | 2,2 |
| De 50 a 60 | 100 | 2,5 |

## Criterios de aceptación

Las posiciones son las del centro, en píxeles. Con fotogramas de 1/60 s se admite 1 píxel de
diferencia.

La velocidad, en `tests/unit/test_enemy_patrol.gd`, con un enemigo que empieza en x = 40:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | A los 10 s pasa de 40 a 52 píxeles por segundo: está en x = 160 a los 9 s, en 120 a los 10 y en 68 a los 11 | R-10, R-16 | `test_speeds_up_at_ten_seconds` |
| C-2 | A los 20 s pasa de 52 a 64: está en x = 132 a los 19 s, en 80 a los 20 y, tras dar la vuelta en x = 40, en 64 a los 21 | R-16 | `test_speeds_up_at_twenty_seconds` |
| C-3 | A los 30 s pasa de 64 a 76: está en x = 96 a los 29 s, en 160 a los 30 y en 236 a los 31 | R-16 | `test_speeds_up_at_thirty_seconds` |
| C-4 | A los 40 s pasa de 76 a 88: está en x = 196 a los 39 s, en 120 a los 40 y, tras dar la vuelta en x = 40, en 48 a los 41 y en 136 a los 42 | R-16 | `test_speeds_up_at_forty_seconds` |
| C-5 | A los 50 s pasa de 88 a 100: está en x = 272 a los 49 s, en 200 a los 50 y en 100 a los 51 | R-16 | `test_speeds_up_at_fifty_seconds` |
| C-6 | El resultado no depende del tamaño de los pasos ni sale de los extremos: a los 59,5 s está en x = 210, en un solo paso o en pasos de 1/60 s | R-09, R-16 | `test_step_size_does_not_change_the_patrol` (cambia) |
| C-7 | Tras acelerar sigue dando la vuelta en el extremo izquierdo: está en x = 64 a los 12 s y en 116 a los 13, ya hacia la derecha | R-09, R-16 | `test_turns_at_the_left_end` (cambia) |

En la partida, en `tests/integration/test_enemies.gd` y `tests/integration/test_pause.gd`:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-8 | Aceleran los dos, cada uno a su altura: están en (120, 45) y (200, 135) a los 10 s, y en (68, 45) y (252, 135) a los 11 | R-16, R-23 | `test_both_enemies_speed_up` |
| C-9 | Si se acaba el tiempo, se detienen también con la velocidad más alta: a los 59,5 s están en (210, 45) y (110, 135), y desde los 60 no se mueven | R-16, R-27 | `test_enemies_stop_when_time_runs_out` (cambia) |
| C-10 | El tiempo en pausa no cuenta: si se pausa 20 s a los 5 s de partida, los enemigos están en (240, 45) y (80, 135) a los 7 s de juego, en (120, 45) y (200, 135) a los 10, y en (68, 45) y (252, 135) a los 11 | R-13, R-16 | `test_paused_time_does_not_speed_up_enemies` |

Tres tests existentes dejan de ser válidos, porque esperan posiciones posteriores a los 10 s sin
aceleración. Solo cambian esas posiciones:

- `test_turns_at_the_left_end`: x = 64 a los 12 s y 116 a los 13, en lugar de 40 y 80.
- `test_step_size_does_not_change_the_patrol`: x = 210 en lugar de 60.
- `test_enemies_stop_when_time_runs_out`: x = 210 y 110 en lugar de 60 y 260.

Se ha comprobado aplicando la regla de forma provisional: los demás tests de `main` pasan sin cambios.

## Diseño

La aceleración vive en `logic/enemy_patrol.gd`, que ya guarda la velocidad y el recorrido. Cada
patrulla cuenta el tiempo que lleva avanzando y de él obtiene su velocidad. Si un paso cruza uno de
los cambios, cada parte se recorre a su velocidad (C-6).

`scenes/main.gd` y `scenes/enemy.gd` no cambian: ya avanzan las dos patrullas a la vez que el reloj,
y dejan de hacerlo en pausa y al terminar. Por eso la pausa no cuenta (C-10) y no hace falta pasar a
los enemigos el tiempo de la partida. Cada partida crea patrullas nuevas, así que empieza a 40.

Archivos que se pueden tocar:

- `logic/enemy_patrol.gd`
- `tests/unit/test_enemy_patrol.gd`
- `tests/integration/test_enemies.gd`
- `tests/integration/test_pause.gd`

## Fuera de alcance

- Avisar de que los enemigos aceleran, con texto, color o sonido.
- Que aparezcan más enemigos o cambie su recorrido o su tamaño.
- Que cambien la velocidad del jugador, las monedas o la invulnerabilidad.
- Elegir la dificultad o conservarla de una partida a otra.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **La velocidad sube de golpe** a los 10, 20, 30, 40 y 50 s (C-1 a C-5), no poco a poco.
2. **También sube a los 30, 40 y 50 s**, hasta 2,5 veces la inicial (C-3, C-4, C-5). La issue solo
   nombra los 10 y los 20 s, pero R-16 dice «cada 10 segundos». A los 60 s no hay otra subida, porque
   la partida termina.
3. **Los 40 píxeles por segundo de R-10 son la velocidad inicial** (C-1).
4. **Los 10 segundos son de juego**: la pausa no cuenta (C-10).

Riesgo: desde los 40 s los enemigos (88 y 100 píxeles por segundo) son más rápidos que el jugador (80,
R-02). Huir en línea recta por su recorrido deja de bastar: hay que apartarse en vertical.

Riesgo: un enemigo más rápido también pasa antes de largo, y cerca de un extremo puede hacer menos
daño. Quieto en (272, 45), el jugador lo toca durante 1,2 s al principio, que cuestan 2 vidas, y
durante 0,9 s o menos en cada visita desde los 10 s, que cuestan 1.
