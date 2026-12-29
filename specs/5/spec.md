# 5: Enemigo que patrulla

## Problema y comportamiento esperado

El jugador ya tiene 3 vidas e invulnerabilidad, pero nada en la partida puede golpearlo. Con este
cambio hay 2 enemigos rojos que patrullan en horizontal, uno por la parte alta y otro por la baja.
Tocar a uno quita una vida, y seguir tocándolo cuando acaba la invulnerabilidad quita otra. Las
vidas restantes se ven arriba, en el centro.

## Criterios de aceptación

Las posiciones son las del centro, en píxeles. El **enemigo de arriba** va por y = 45 y el **de
abajo**, por y = 135. Con fotogramas de 1/60 s se admite 1 píxel de diferencia en la posición y
un fotograma en los tiempos.

Patrulla, en `tests/unit/test_enemy_patrol.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Desde x = 40, avanza a 40 píxeles por segundo: tras 1 s está en x = 80 | R-10, R-23 | `test_moves_forty_pixels_per_second` |
| C-2 | Cambia de sentido en el extremo derecho: a los 6 s está en x = 280 y a los 7 s, en x = 240 | R-09, R-23 | `test_turns_at_the_right_end` |
| C-3 | Cambia de sentido en el extremo izquierdo: a los 12 s está en x = 40 y a los 13 s, en x = 80 | R-09, R-23 | `test_turns_at_the_left_end` |
| C-4 | El que empieza en x = 280 hace el recorrido inverso: x = 240 al cabo de 1 s, x = 40 a los 6 s y x = 80 a los 7 s | R-09, R-23 | `test_can_start_at_the_right_end` |
| C-5 | El resultado no depende del tamaño de los pasos ni sale de los extremos: a los 59,5 s está en x = 60, en un solo paso o en pasos de 1/60 s | R-09, R-23 | `test_step_size_does_not_change_the_patrol` |

Enemigos en la partida, en `tests/integration/test_enemies.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-6 | La partida empieza con 2 enemigos rojos de 16 × 16, en (40, 45) y (280, 135) | R-10, R-22, R-23 | `test_starts_with_two_red_enemies` |
| C-7 | Cada uno patrulla a su altura: al cabo de 1 s están en (80, 45) y (240, 135); a los 7 s, en (240, 45) y (80, 135) | R-09, R-10, R-23 | `test_enemies_patrol_at_their_own_height` |
| C-8 | Tocar a cualquiera de los dos quita 1 vida y el jugador empieza a parpadear | R-04, R-21 | `test_touching_an_enemy_takes_a_life` |
| C-9 | Tocarse solo por el borde no es un golpe: con el enemigo de arriba encima, el jugador conserva las 3 vidas en y = 61 y pierde una en y = 60 | R-04 | `test_sharing_an_edge_is_not_a_hit` |
| C-10 | Si el enemigo pasa de largo, quita solo 1 vida: con el jugador quieto en (160, 45), a los 5 s quedan 2 | R-08, R-24 | `test_enemy_passing_by_takes_one_life` |
| C-11 | Si el contacto continúa, hay otro golpe al acabar la invulnerabilidad: quedan 2 vidas a los 0,9 s del primer golpe y 1 a los 1,1 s | R-08, R-24 | `test_staying_in_contact_takes_another_life` |
| C-12 | Si el contacto quita la tercera vida, se ve «Fin» y los enemigos se detienen | R-03, R-20, R-27 | `test_enemies_stop_when_lives_run_out` |
| C-13 | Si se acaba el tiempo, los enemigos se detienen y tocarlos ya no quita vidas | R-07, R-27 | `test_enemies_stop_when_time_runs_out` |

Vidas en pantalla, en `tests/integration/test_lives_display.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-14 | Al empezar se ve «3», solo el número, centrado en x = 160 y a la misma altura que la puntuación y el tiempo | R-30, R-31 | `test_lives_are_shown_at_the_top_center` |
| C-15 | El número baja en el mismo momento del golpe («3», «2», «1») y no cambia con un golpe ignorado | R-08, R-31 | `test_lives_go_down_with_each_hit` |
| C-16 | Al perder la última vida se sigue viendo, con «0» | R-32 | `test_zero_lives_are_shown_at_the_end` |
| C-17 | Si se acaba el tiempo, se siguen viendo las vidas que quedaban: con un golpe recibido, «2» | R-32 | `test_remaining_lives_are_shown_when_time_runs_out` |

Ningún test existente deja de ser válido. En `test_coins.gd` el jugador pasa por el recorrido del
enemigo de arriba y puede perder una vida, pero esos tests solo comprueban monedas y puntos.

## Diseño

El recorrido vive en `logic/enemy_patrol.gd`, una clase sin nodos. Guarda los extremos y la
velocidad, avanza con `advance(delta)`, igual que `Countdown` y `PlayerLives`, y dice en qué x está
el enemigo. Lo que sobra de un paso al llegar a un extremo se recorre en el otro sentido (C-5).

`scenes/enemy.tscn` y su script muestran un enemigo con un `ColorRect` y lo colocan donde dice su
patrulla. `scenes/main.tscn` contiene los dos, dibujados por encima de las monedas y por debajo del
jugador, y el texto de las vidas.

`scenes/main.gd` coordina, como hasta ahora. En cada paso de la partida avanza el tiempo y la
invulnerabilidad, mueve a los enemigos y, si alguno se solapa con el jugador, llama a
`hit_player()`, que ya existe e ignora los golpes durante la invulnerabilidad. Al terminar la
partida deja de hacerlo, y por eso los enemigos se detienen.

El contacto se comprueba en cada paso comparando rectángulos, no con la señal `area_entered` que
usan las monedas: esa señal solo avisa al empezar el contacto, así que no cumpliría R-24, y también
salta cuando dos áreas se tocan solo por el borde.

`logic/player_lives.gd` no cambia: ya cuenta las vidas y la invulnerabilidad.

Archivos que se pueden tocar:

- `logic/enemy_patrol.gd` (nuevo)
- `scenes/enemy.gd` (nuevo)
- `scenes/enemy.tscn` (nuevo)
- `scenes/main.gd`
- `scenes/main.tscn`
- `tests/unit/test_enemy_patrol.gd` (nuevo)
- `tests/integration/test_enemies.gd` (nuevo)
- `tests/integration/test_lives_display.gd` (nuevo)
- Los `.uid` que Godot genera para los scripts nuevos de esta lista

## Fuera de alcance

- Que los enemigos aceleren durante la partida: issue 9.
- Detenerlos en pausa: issue 7.
- Que persigan al jugador, se muevan en vertical o cambien de recorrido.
- Sprites, sonidos o animación del golpe, aparte del parpadeo que ya existe.
- Empezar otra partida después de «Fin»: issue 10.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **Tocar es solaparse** (C-9). Si los bordes coinciden sin que un cuadrado entre en el otro, no
   hay golpe.
2. **El enemigo da la vuelta sin detenerse** (C-2, C-3). Ida y vuelta duran 12 s exactos.
3. **El golpe no afecta al enemigo ni mueve al jugador.** El enemigo sigue su recorrido y lo
   atraviesa.
4. **Enemigos y monedas se ignoran.** Un enemigo pasa por encima de las monedas sin recogerlas, y
   una moneda nueva puede aparecer donde hay un enemigo: R-06 solo excluye al jugador y a las
   demás monedas.
5. **El rojo es `Color(1, 0.2, 0.2)`**, que se distingue del azul del jugador y del amarillo de las
   monedas. R-22 no fija el tono.

Consecuencia de R-24: cerca de un extremo, el enemigo va y vuelve sin dejar de tocar al jugador.
Quieto en (272, 45), el contacto dura 1,2 s y cuesta 2 vidas en lugar de 1.
