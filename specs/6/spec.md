# 6: Guardar récord

## Problema y comportamiento esperado

Al terminar la partida, la puntuación se pierde. Con este cambio, el juego guarda la mejor en un
archivo cuando la partida termina, por tiempo o por vidas, y la conserva al cerrarlo y volver a
abrirlo. El récord todavía no se ve en pantalla: se mostrará en el menú de inicio (R-29, issue 10).

## Criterios de aceptación

La regla, en `tests/unit/test_high_score.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-1 | Con un récord de 5, terminar con 6 puntos lo cambia a 6 | R-11 | `test_beating_the_record_updates_it` |
| C-2 | Con un récord de 5, terminar con 5 no lo cambia | R-11 | `test_a_tie_does_not_count` |
| C-3 | Con un récord de 5, terminar con 4 no lo cambia | R-11 | `test_a_lower_score_does_not_count` |
| C-4 | Sin récord previo se parte de 0: 1 punto ya es récord y 0 puntos, no | R-11 | `test_first_record_needs_one_point` |

El guardado en la partida, en `tests/integration/test_high_score_saving.gd` (nuevo):

| ID | Criterio | Regla | Test que lo demuestra |
|---|---|---|---|
| C-5 | Con un récord guardado de 5, si se acaba el tiempo con 6 puntos queda guardado 6 | R-07, R-11 | `test_record_is_saved_when_time_runs_out` |
| C-6 | Con un récord guardado de 5, si se pierde la última vida con 6 puntos queda guardado 6 | R-03, R-12 | `test_record_is_saved_when_lives_run_out` |
| C-7 | Con un récord guardado de 5, terminar con 5 o con 4 puntos deja guardado 5 | R-11 | `test_tie_or_lower_score_keeps_the_saved_record` |
| C-8 | Se conserva al volver a abrir el juego: una partida termina con 3 puntos; otra, abierta de nuevo, con 2, y sigue guardado 3; una tercera, con 4, y queda guardado 4 | R-11, R-28 | `test_record_survives_reopening_the_game` |
| C-9 | Solo cuenta una partida terminada: con un récord guardado de 5 y 6 puntos a los 59,5 s, sigue guardado 5 | R-11, R-12 | `test_unfinished_game_does_not_save` |
| C-10 | Terminar la primera partida con 0 puntos no crea el archivo | R-11 | `test_zero_points_do_not_create_a_record` |
| C-11 | Un archivo dañado (vacío, con «hola» o con «-5») equivale a no tener récord: terminar con 1 punto guarda 1 | R-28 | `test_damaged_file_counts_as_no_record` |
| C-12 | Si no se puede escribir el archivo, la partida termina igual: se ven «Fin» y la puntuación | R-20 | `test_game_ends_even_if_saving_fails` |

Ningún test existente deja de ser válido. Los que terminan una partida lo hacen con 0 puntos, así
que no escriben en el récord real de quien los ejecuta.

## Diseño

La regla vive en `logic/high_score.gd`, una clase sin nodos ni archivos: conoce el récord actual y
decide si una puntuación lo supera.

`scenes/high_score_file.gd` lee y escribe el récord. No va en `logic/` porque esa carpeta no usa
archivos, ni dentro de `main.gd` porque el menú de la issue 10 también tendrá que leerlo. El archivo
es `user://high_score.txt` y contiene solo el número, en texto.

`scenes/main.gd` los une al terminar la partida, en el punto por el que ya pasan los dos finales:
lee el récord guardado, lo compara con la puntuación y escribe solo si lo supera. La ruta del
archivo se puede cambiar antes de que empiece la partida. Los tests nuevos usan una ruta temporal,
distinta en cada ejecución, y la borran al acabar, porque `user://` se comparte entre worktrees.

Archivos que se pueden tocar:

- `logic/high_score.gd` (nuevo)
- `scenes/high_score_file.gd` (nuevo)
- `scenes/main.gd`
- `tests/unit/test_high_score.gd` (nuevo)
- `tests/integration/test_high_score_saving.gd` (nuevo)
- Los `.uid` que Godot genera para los scripts nuevos de esta lista

## Fuera de alcance

- Ver el récord, en el menú o en la partida, o avisar de que se ha superado: issue 10 para el menú;
  lo demás no está previsto.
- Empezar otra partida después de «Fin»: issue 10. Hasta entonces hay que cerrar y volver a abrir.
- Guardar varias puntuaciones, nombres o fechas.
- Borrar el récord desde el juego, protegerlo contra cambios a mano o compartirlo entre equipos.

## Riesgos y preguntas abiertas

No hay preguntas abiertas. Al fusionar se aprueban estas interpretaciones:

1. **Sin récord previo se parte de 0** (C-4, C-10). Terminar con 0 puntos no es un récord.
2. **Cerrar el juego a mitad de partida no guarda nada** (C-9), aunque se vaya por encima del
   récord. R-12 habla de partidas que terminan.
3. **Un archivo dañado cuenta como si no hubiera récord** (C-11). El juego no avisa, y el siguiente
   récord lo sustituye.
4. **Si no se puede guardar, el juego no avisa** (C-12). La partida termina con normalidad y ese
   récord se pierde.

Riesgo: el récord es propio de cada equipo y, en la versión web, de cada navegador. Borrar los datos
del sitio lo elimina.
