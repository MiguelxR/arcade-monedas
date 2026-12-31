# 9: Dificultad creciente

## Problema y comportamiento esperado

La partida es igual de difícil al principio que al final. Con este cambio, los dos enemigos aceleran
cada 15 segundos: empiezan a 40 píxeles por segundo y ganan 4, el 10 % de esa velocidad, a los 15,
30 y 45 segundos. Su recorrido no cambia.

| Segundos de partida | Velocidad | Respecto a la inicial |
|---|---|---|
| De 0 a 15 | 40 | 1 |
| De 15 a 30 | 44 | 1,1 |
| De 30 a 45 | 48 | 1,2 |
| De 45 a 60 | 52 | 1,3 |

## Criterios de aceptación

Las posiciones son las del centro, en píxeles. Con fotogramas de 1/60 s se admite 1 píxel de
diferencia.

La velocidad, en `tests/unit/test_enemy_patrol.gd`, con un enemigo que empieza en x = 40:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | A los 15 s pasa de 40 a 44 píxeles por segundo: está en x = 120 a los 14 s, en 160 a los 15 y en 204 a los 16 | R-10, R-16 | `test_speeds_up_at_fifteen_seconds` |
| C-2 | A los 30 s pasa de 44 a 48: está en x = 264 a los 29 s, en 220 a los 30 y en 172 a los 31 | R-16 | `test_speeds_up_at_thirty_seconds` |
| C-3 | A los 45 s pasa de 48 a 52: está en x = 52 a los 44 s, en 100 a los 45 y en 152 a los 46 | R-16 | `test_speeds_up_at_forty_five_seconds` |
| C-4 | El resultado no depende del tamaño de los pasos ni sale de los extremos: a los 59,5 s está en x = 186, en un solo paso o en pasos de 1/60 s | R-09, R-16 | `test_step_size_does_not_change_the_patrol` (cambia) |

En la partida, en `tests/integration/test_enemies.gd` y `tests/integration/test_pause.gd`:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-5 | Aceleran los dos, cada uno a su altura: están en (160, 45) y (160, 135) a los 15 s, y en (204, 45) y (116, 135) a los 16 | R-16, R-23 | `test_both_enemies_speed_up` |
| C-6 | Si se acaba el tiempo, se detienen también con la velocidad más alta: a los 59,5 s están en (186, 45) y (134, 135), y desde los 60 no se mueven | R-16, R-27 | `test_enemies_stop_when_time_runs_out` (cambia) |
| C-7 | El tiempo en pausa no cuenta: si se pausa 20 s a los 10 s de partida, los enemigos están en (80, 45) y (240, 135) a los 11 s de juego, en (160, 45) y (160, 135) a los 15, y en (204, 45) y (116, 135) a los 16 | R-13, R-16 | `test_paused_time_does_not_speed_up_enemies` |

Dos tests existentes dejan de ser válidos, porque esperan la posición de los 59,5 s sin aceleración.
Solo cambian esas posiciones:

- `test_step_size_does_not_change_the_patrol`: x = 186 en lugar de 60.
- `test_enemies_stop_when_time_runs_out`: x = 186 y 134 en lugar de 60 y 260.

Se ha comprobado aplicando la regla de forma provisional: los demás tests pasan sin cambios.

## Diseño

La aceleración vive en `logic/enemy_patrol.gd`, que ya guarda la velocidad y el recorrido. Cada
patrulla cuenta el tiempo que lleva avanzando y de él obtiene su velocidad. Si un paso cruza uno de
los cambios, cada parte se recorre a su velocidad (C-4).

`scenes/main.gd` y `scenes/enemy.gd` no cambian: ya avanzan las dos patrullas a la vez que el reloj,
y dejan de hacerlo en pausa y al terminar. Por eso la pausa no cuenta (C-7) y no hace falta pasar a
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

1. **La velocidad sube de golpe** a los 15, 30 y 45 s (C-1, C-2, C-3), no poco a poco.
2. **También sube a los 45 s**, a 1,3 veces la inicial (C-3). La issue solo nombra los 15 y los 30 s,
   pero R-16 dice «cada 15 segundos». A los 60 s no hay otra subida, porque la partida termina.
3. **Los 40 píxeles por segundo de R-10 son la velocidad inicial** (C-1).
4. **Los 15 segundos son de juego**: la pausa no cuenta (C-7).

Riesgo: un enemigo más rápido también pasa antes de largo, y cerca de un extremo puede hacer menos
daño. Quieto en (272, 45), el jugador lo toca durante 1,2 s al principio, que cuestan 2 vidas, y
durante 0,9 s desde los 45 s, que cuestan 1.
