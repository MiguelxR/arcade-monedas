# 8: Moneda especial

## Problema y comportamiento esperado

Todas las monedas valen lo mismo, así que da igual cuál se recoja. Con este cambio, cada décima
moneda que aparece es especial: es rosa y suma 5 puntos. La primera sale al recoger la quinta moneda
de la partida y, a partir de ahí, sale una cada 10 recogidas.

## Criterios de aceptación

Las reglas, en `tests/unit/test_coin_sequence.gd` (nuevo) y `tests/unit/test_score.gd`:

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | De las 30 primeras monedas que aparecen, son especiales la 10, la 20 y la 30, y ninguna más | R-15 | `test_only_every_tenth_coin_is_special` |
| C-2 | Con 1 punto, una moneda especial deja la puntuación en 6; una normal después, en 7 | R-05, R-14 | `test_a_special_coin_adds_five_points` |

La moneda en la partida, en `tests/integration/test_special_coin.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-3 | Las 5 monedas iniciales son amarillas y siguen siéndolo todas tras recoger 4. Al recoger la quinta aparece una rosa, y solo una | R-15, R-26 | `test_first_special_coin_appears_after_collecting_five` |
| C-4 | La especial mide 8 × 8, como la normal, y es de color `Color(1, 0.4, 0.8)` | R-17, R-26 | `test_special_coin_is_pink_and_the_same_size` |
| C-5 | Con 5 puntos, cuando el jugador toca la especial, la puntuación pasa a «10», esa moneda desaparece y aparece otra normal: sigue habiendo 5 | R-06, R-14 | `test_touching_the_special_coin_adds_five_points` |
| C-6 | Recoger la especial cuenta como recoger cualquier otra: si es la sexta, la segunda especial aparece al recoger la decimoquinta, con 19 puntos, y no antes | R-14, R-15 | `test_next_special_coin_appears_ten_coins_later` |
| C-7 | La especial no caduca y puede haber varias: si no se recoge, sigue en su sitio tras otras 10 recogidas y entonces hay 2 rosas entre las 5 monedas | R-06, R-15 | `test_special_coin_stays_until_collected` |
| C-8 | Cada partida empieza su propia cuenta: tras una en la que se recogieron 3 monedas, en la siguiente la primera especial también aparece al recoger la quinta | R-15 | `test_each_game_starts_its_own_count` |

Ningún test existente deja de ser válido. El único que recoge más de 4 monedas es
`test_high_score_saving.gd`, que recoge 6: aparece una especial, pero recoge siempre la más antigua,
que es normal, y sigue sumando 6 puntos.

## Diseño

La frecuencia vive en `logic/coin_sequence.gd`, una clase nueva sin nodos: cuenta las monedas que
han aparecido y dice si la siguiente es especial. Cuenta apariciones, no recogidas, como pide R-15.
Los 5 puntos viven en `logic/score.gd`, junto al punto de la moneda normal, que no cambia.

`scenes/coin.gd` guarda si la moneda es especial y, si lo es, se pinta de rosa. Es la misma escena:
tamaño, contacto y colocación no cambian, así que `coin.tscn` tampoco.

`scenes/main.gd` los une. Tiene un solo punto donde crea monedas, tanto las iniciales como las que
sustituyen a otra: allí pregunta a la cuenta. Al recoger una, suma los puntos que correspondan. La
pausa, el final de la partida y el récord siguen el camino que ya existe, sin casos aparte.

Los tests nuevos no deben terminar ninguna partida, porque tendrían puntos y escribirían en el
récord real. Si alguno la termina, cambia antes la ruta del récord.

Archivos que se pueden tocar:

- `logic/coin_sequence.gd` (nuevo)
- `logic/score.gd`
- `scenes/coin.gd`
- `scenes/main.gd`
- `tests/unit/test_coin_sequence.gd` (nuevo)
- `tests/unit/test_score.gd`
- `tests/integration/test_special_coin.gd` (nuevo)
- Los `.uid` que Godot genera para los scripts nuevos de esta lista

## Fuera de alcance

- Que la moneda especial desaparezca si no se recoge a tiempo.
- Avisar de que ha aparecido o mostrar «+5» al recogerla.
- Sonidos, animaciones o un sprite propio: es un cuadrado, como la normal.
- Colocarla en un sitio más difícil o lejos del jugador.
- Otros tipos de moneda u otros premios.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **La especial es una de las 5 monedas en pantalla** (C-5, C-7), no una sexta. R-06 no distingue
   tipos.
2. **No caduca y se pueden acumular** (C-7). Quien no las recoja puede llegar a tener varias rosas
   a la vez.
3. **La cuenta empieza de cero en cada partida** (C-8).
4. **El rosa es `Color(1, 0.4, 0.8)`** (C-4). R-26 no fija el tono. Los enemigos son rojos,
   `Color(1, 0.2, 0.2)`, pero miden el doble de lado y se mueven.

Riesgo: para quien no distingue bien los colores, la especial puede parecerse a una normal, porque
solo cambia el color (R-26).
