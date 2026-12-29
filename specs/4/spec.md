# 4: Invulnerabilidad

## Problema y comportamiento esperado

Hoy cada golpe quita una vida, aunque lleguen varios seguidos: tres golpes casi simultáneos
acabarían la partida. Con este cambio, el golpe que quita una vida hace al jugador invulnerable
durante 1 segundo, y los golpes que reciba en ese tiempo no cuentan.

Todavía no hay enemigos, así que esta issue entrega la regla y sus tests. En la partida se
notará con la issue 5.

## Criterios de aceptación

Todos los tests están en `tests/unit/test_player_lives.gd`. Cada partida empieza con 3 vidas.

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Tres golpes, a los 0, 0 y 0,75 s, quitan 1 vida: quedan 2 | R-08 | `test_hits_within_a_second_take_one_life` |
| C-2 | Dos golpes separados 1,25 s quitan 2 vidas: queda 1 | R-04, R-08 | `test_hits_more_than_a_second_apart_take_two_lives` |
| C-3 | Dos golpes separados exactamente 1 s quitan 2 vidas: queda 1 | R-08 | `test_hit_exactly_one_second_later_takes_a_life` |
| C-4 | Un golpe ignorado no alarga la invulnerabilidad: con golpes a los 0, 0,75 y 1,25 s cuentan el primero y el tercero, y queda 1 vida | R-08 | `test_ignored_hit_does_not_extend_invulnerability` |
| C-5 | Cada golpe que quita una vida da otro segundo completo: con golpes a los 0, 1,25 y 2 s cuentan los dos primeros, y queda 1 vida | R-08 | `test_each_lost_life_gives_a_full_second` |
| C-6 | La partida empieza sin invulnerabilidad: el primer golpe quita 1 vida | R-04, R-08 | `test_a_hit_takes_one_life` (existente, sin cambios) |
| C-7 | La partida sigue terminando con 0 vidas, tras tres golpes separados 1 s | R-03, R-08 | `test_game_ends_only_when_no_lives_remain` (existente, modificado) |

Test existente que deja de ser válido:

- `test_game_ends_only_when_no_lives_remain` da tres golpes sin que pase el tiempo y espera
  perder tres vidas, lo que contradice R-08. Se deja pasar 1 s entre golpes; sus comprobaciones
  no cambian.

## Diseño

La regla vive en `PlayerLives` (`logic/player_lives.gd`), que ya decide qué hace un golpe. Quien
avisa de un golpe no necesita saber si el jugador es invulnerable.

`PlayerLives` guarda la invulnerabilidad que queda y la descuenta con `advance(delta)`, el mismo
método que ya usa `Countdown`. Así los tests controlan el tiempo sin esperas reales, y una pausa
futura podrá detenerla dejando de llamarlo.

Hoy ninguna escena usa `PlayerLives`. La issue 5 la conectará con `scenes/main.gd`, que tendrá
que avisar de los golpes y llamar a `advance(delta)`.

Archivos que se pueden tocar:

- `logic/player_lives.gd`
- `tests/unit/test_player_lives.gd`

## Fuera de alcance

- Enemigos, golpes reales en la partida y su final al perder las vidas: issue 5.
- Qué pasa si un enemigo sigue tocando al jugador cuando acaba la invulnerabilidad: issue 5.
- Mostrar las vidas o señalar la invulnerabilidad, por ejemplo con un parpadeo: ninguna regla
  lo pide.
- Detener la invulnerabilidad en pausa: issue 7.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones de R-08:

1. **Justo a 1 s, el golpe cuenta** (C-3). La issue solo define «menos de 1 s» y «después de
   1 s».
2. **Un golpe ignorado no reinicia el segundo** (C-4). «Tras un golpe» se lee como «tras un golpe
   que quita una vida». Si lo reiniciara, una serie de golpes seguidos haría al jugador
   invulnerable sin límite.

Riesgo: al sumar fotogramas de 1/60 s, el redondeo puede alargar la invulnerabilidad un
fotograma. No se nota al jugar y no se corrige.
