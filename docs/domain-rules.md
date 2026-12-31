# Reglas del juego

Solo se implementan reglas en estado **Confirmada**. Las que están **Por confirmar** son
propuestas: el mantenedor las cambia o las confirma antes de empezar su issue.

| ID | Regla | Estado | Issue |
|---|---|---|---|
| R-01 | El área de juego mide 320 × 180 píxeles y el jugador no puede salir de ella | Confirmada | Base |
| R-02 | El jugador mide 16 × 16 y se mueve a 80 píxeles por segundo, también en diagonal | Confirmada | Base |
| R-03 | El jugador empieza con 3 vidas; con 0 termina la partida | Confirmada | 1 |
| R-04 | Un golpe de un enemigo quita 1 vida | Confirmada | 1 |
| R-05 | Una moneda normal suma 1 punto | Confirmada | 2 |
| R-06 | Hay 5 monedas en pantalla; al recoger una, aparece otra dentro del área, sin solaparse con el jugador ni con otra moneda | Confirmada | 2 |
| R-07 | La partida dura 60 segundos y termina al llegar a 0 | Confirmada | 3 |
| R-08 | Tras un golpe, el jugador es invulnerable durante 1 segundo | Confirmada | 4 |
| R-09 | Un enemigo que patrulla va y viene entre dos puntos y cambia de sentido en cada extremo | Confirmada | 5 |
| R-10 | Hay 2 enemigos que patrullan, a 40 píxeles por segundo | Confirmada | 5 |
| R-11 | El récord se guarda solo si la puntuación lo supera; un empate no cuenta | Confirmada | 6 |
| R-12 | El récord cuenta también si la partida termina por perder las vidas | Confirmada | 6 |
| R-13 | En pausa no avanza nada: ni tiempo, ni enemigos, ni jugador, ni su invulnerabilidad, ni su parpadeo. Si el parpadeo lo oculta al pausar, no se le ve hasta reanudar | Confirmada | 7 |
| R-14 | Una moneda especial suma 5 puntos | Confirmada | 8 |
| R-15 | Exactamente cada décima moneda que aparece es especial; no depende del azar. Las 5 iniciales cuentan, así que la primera especial aparece tras recoger 5 | Confirmada | 8 |
| R-16 | Cada 10 segundos los enemigos que patrullan ganan un 30 % de su velocidad inicial | Confirmada | 9 |
| R-17 | Una moneda mide 8 × 8 píxeles | Confirmada | 2 |
| R-18 | La puntuación se ve en la esquina superior izquierda | Confirmada | 2 |
| R-19 | Los segundos restantes se ven en la esquina superior derecha, redondeados hacia arriba | Confirmada | 3 |
| R-20 | Al terminar la partida, el jugador se queda quieto, no se recogen más monedas y se ve «Fin» en el centro, con la puntuación visible | Confirmada | 3 |
| R-21 | Mientras es invulnerable, el jugador parpadea: alterna entre oculto y visible cada 0,1 segundos, empezando por oculto. Al acabar la invulnerabilidad o la partida, queda visible | Confirmada | 4 |
| R-22 | Un enemigo mide 16 × 16 píxeles. Los que patrullan son de color rojo | Confirmada | 5 |
| R-23 | Los 2 enemigos que patrullan lo hacen en horizontal, con el centro entre x = 40 y x = 280. Uno va por y = 45 y empieza en x = 40; el otro va por y = 135 y empieza en x = 280 | Confirmada | 5 |
| R-24 | Si el jugador sigue tocando a un enemigo cuando acaba su invulnerabilidad, recibe otro golpe | Confirmada | 5 |
| R-25 | La tecla P pausa y reanuda la partida. En pausa se ve «Pausa» en el centro. Con la partida terminada, P no hace nada | Confirmada | 7 |
| R-26 | La moneda especial mide lo mismo que la normal y es de color rosa | Confirmada | 8 |
| R-27 | Al terminar la partida, los enemigos se detienen | Confirmada | 5 |
| R-28 | El récord se conserva al cerrar y volver a abrir el juego | Confirmada | 6 |
| R-29 | El récord se muestra en el menú de inicio, no antes de la issue 10 | Confirmada | 10 |
| R-30 | Las vidas restantes se ven arriba, en el centro | Confirmada | 5 |
| R-31 | Las vidas se muestran solo con el número («3»), como la puntuación y el tiempo | Confirmada | 5 |
| R-32 | Al terminar la partida, las vidas siguen visibles; muestran «0» si se perdieron todas | Confirmada | 5 |
| R-33 | El juego se abre en el menú de inicio. De arriba abajo y centrados se ven el título «Arcade de monedas», el botón «Jugar» y el récord | Confirmada | 10 |
| R-34 | «Jugar» abre una partida nueva. Aparece seleccionado y se activa con un clic o con Intro | Confirmada | 10 |
| R-35 | El récord del menú se ve como «Récord: 12». Si aún no hay récord, «Récord: 0» | Confirmada | 10 |
| R-36 | Con la partida terminada, Intro vuelve al menú, que muestra el récord actualizado. Antes de terminar, no hace nada | Confirmada | 10 |
| R-37 | Además de los que patrullan, hay 1 enemigo perseguidor, de color morado. Está desde el principio de la partida y empieza en la esquina superior derecha, con el centro en x = 312, y = 8 | Confirmada | 11 |
| R-38 | El perseguidor va siempre en línea recta hacia la posición actual del jugador, también mientras este es invulnerable. Ni las monedas ni los otros enemigos lo frenan | Confirmada | 11 |
| R-39 | El perseguidor empieza a 30 píxeles por segundo, en cualquier dirección, y gana 8 cada 10 segundos, hasta 70 en los últimos 10. Siempre es más lento que el jugador | Confirmada | 11 |
