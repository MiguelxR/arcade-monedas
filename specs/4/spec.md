# 4: Invulnerabilidad

## Problema y comportamiento esperado

Hoy cada golpe quita una vida, aunque lleguen varios seguidos: tres golpes casi simultáneos
acabarían la partida. Con este cambio, el golpe que quita una vida hace al jugador invulnerable
durante 1 segundo, y los golpes que reciba en ese tiempo no cuentan. Mientras dura, el jugador
parpadea.

Todavía no hay enemigos, así que esta issue deja la escena preparada para recibir golpes y lo
demuestra con tests. En la partida se notará con la issue 5.

## Criterios de aceptación

Cada partida empieza con 3 vidas. Los tiempos se cuentan desde el primer golpe.

Reglas, en `tests/unit/test_player_lives.gd`:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Tres golpes, a los 0, 0 y 0,75 s, quitan 1 vida: quedan 2 | R-08 | `test_hits_within_a_second_take_one_life` |
| C-2 | Dos golpes separados 1,25 s quitan 2 vidas: queda 1 | R-04, R-08 | `test_hits_more_than_a_second_apart_take_two_lives` |
| C-3 | Dos golpes separados exactamente 1 s quitan 2 vidas: queda 1 | R-08 | `test_hit_exactly_one_second_later_takes_a_life` |
| C-4 | Un golpe ignorado no alarga la invulnerabilidad: con golpes a los 0, 0,75 y 1,25 s cuentan el primero y el tercero, y queda 1 vida | R-08 | `test_ignored_hit_does_not_extend_invulnerability` |
| C-5 | Cada golpe que quita una vida da otro segundo completo: con golpes a los 0, 1,25 y 2 s cuentan los dos primeros, y queda 1 vida | R-08 | `test_each_lost_life_gives_a_full_second` |
| C-6 | La partida empieza sin invulnerabilidad: el primer golpe quita 1 vida | R-04, R-08 | `test_a_hit_takes_one_life` (existente, sin cambios) |
| C-7 | La partida sigue terminando con 0 vidas, tras tres golpes separados 1 s | R-03, R-08 | `test_game_ends_only_when_no_lives_remain` (existente, modificado) |
| C-8 | Durante la invulnerabilidad toca estar oculto o visible en tramos de 0,1 s, empezando por oculto: oculto a los 0,05 s, visible a los 0,15 s, y así hasta visible a los 0,95 s | R-21 | `test_blink_alternates_every_tenth_of_a_second` |
| C-9 | Un golpe ignorado no reinicia el parpadeo: con golpes a los 0 y 0,15 s, sigue tocando estar visible | R-08, R-21 | `test_ignored_hit_does_not_restart_the_blink` |

Escena, en `tests/integration/test_invulnerability.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-10 | El jugador se ve antes del golpe, está oculto a los 0,05 s y se ve a los 0,15 s | R-21 | `test_player_blinks_after_a_hit` |
| C-11 | Pasado 1 s, el jugador se ve y no vuelve a ocultarse: visible a los 1,05 y 1,25 s | R-21 | `test_player_stays_visible_after_invulnerability` |
| C-12 | Si el tiempo llega a 0 en un tramo oculto (golpe con 0,25 s restantes), el jugador queda visible | R-20, R-21 | `test_player_is_visible_when_time_runs_out` |
| C-13 | El golpe que quita la última vida termina la partida: se ve «Fin», el jugador queda quieto y visible, el reloj se detiene y no se recogen más monedas | R-03, R-20, R-21 | `test_losing_the_last_life_ends_the_game` |
| C-14 | Un golpe después del final no hace nada: el jugador sigue visible | R-20, R-21 | `test_hit_after_the_end_does_nothing` |

Test existente que deja de ser válido:

- `test_game_ends_only_when_no_lives_remain` da tres golpes sin que pase el tiempo y espera
  perder tres vidas, lo que contradice R-08. Se deja pasar 1 s entre golpes; sus comprobaciones
  no cambian.

## Diseño

Las reglas viven en `PlayerLives` (`logic/player_lives.gd`), que ya decide qué hace un golpe.
Guarda la invulnerabilidad que queda, la descuenta con `advance(delta)`, el mismo método que ya
usa `Countdown`, e indica si en ese momento toca ver al jugador. Así los tests controlan el
tiempo sin esperas reales, y una pausa futura podrá detenerlo dejando de llamarlo.

`scenes/main.gd` crea `PlayerLives`, le pasa el tiempo junto a la cuenta atrás y aplica el
resultado a la propiedad `visible` del jugador. Ocultarlo no afecta a sus colisiones: sigue
moviéndose y recogiendo monedas.

`Main` tendrá un método público, `hit_player()`, para avisar de un golpe. En esta issue solo lo
llaman los tests; la issue 5 lo llamará cuando un enemigo toque al jugador. Quien avisa no
necesita saber si el jugador es invulnerable. La partida pasa a terminar por tiempo o por vidas,
con el mismo final en ambos casos.

Archivos que se pueden tocar:

- `logic/player_lives.gd`
- `scenes/main.gd`
- `tests/unit/test_player_lives.gd`
- `tests/integration/test_invulnerability.gd` (nuevo)

## Fuera de alcance

- Enemigos y golpes reales en la partida: issue 5.
- Qué pasa si un enemigo sigue tocando al jugador cuando acaba la invulnerabilidad: issue 5.
- Mostrar en pantalla las vidas que quedan: ninguna regla lo pide.
- Detener la invulnerabilidad y el parpadeo en pausa: issue 7.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **Justo a 1 s, el golpe cuenta** (C-3). La issue solo define «menos de 1 s» y «después de
   1 s».
2. **Un golpe ignorado no reinicia el segundo ni el parpadeo** (C-4, C-9). «Tras un golpe» se lee
   como «tras un golpe que quita una vida». Si lo reiniciara, una serie de golpes seguidos haría
   al jugador invulnerable sin límite.
3. **Perder la última vida termina la partida igual que agotar el tiempo** (C-13). R-20 describe
   el final sin distinguir la causa.

Riesgo: al sumar fotogramas de 1/60 s, el redondeo puede alargar la invulnerabilidad o un tramo
del parpadeo un fotograma. No se nota al jugar y no se corrige.
