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
| R-09 | Un enemigo patrulla entre dos puntos y cambia de sentido en cada extremo | Confirmada | 5 |
| R-10 | Hay 2 enemigos, que se mueven a 40 píxeles por segundo | Por confirmar | 5 |
| R-11 | El récord se guarda solo si la puntuación lo supera; un empate no cuenta | Confirmada | 6 |
| R-12 | El récord cuenta también si la partida termina por perder las vidas | Por confirmar | 6 |
| R-13 | En pausa no avanza nada: ni tiempo, ni enemigos, ni invulnerabilidad | Por confirmar | 7 |
| R-14 | Una moneda especial suma 5 puntos | Confirmada | 8 |
| R-15 | Una de cada 10 monedas que aparecen es especial | Por confirmar | 8 |
| R-16 | Cada 15 segundos los enemigos ganan un 10 % de su velocidad inicial | Por confirmar | 9 |
| R-17 | Una moneda mide 8 × 8 píxeles | Confirmada | 2 |
| R-18 | La puntuación se ve en la esquina superior izquierda | Confirmada | 2 |
| R-19 | Los segundos restantes se ven en la esquina superior derecha, redondeados hacia arriba | Confirmada | 3 |
| R-20 | Al terminar la partida, el jugador se queda quieto, no se recogen más monedas y se ve «Fin» en el centro, con la puntuación visible | Confirmada | 3 |
| R-21 | Mientras es invulnerable, el jugador parpadea: alterna entre oculto y visible cada 0,1 segundos, empezando por oculto. Al acabar la invulnerabilidad o la partida, queda visible | Confirmada | 4 |
