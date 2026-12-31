---
name: definir
description: Convierte la idea de una issue en reglas precisas, conversando con el mantenedor, y las abre como PR.
argument-hint: "<número de issue> [idea]"
disable-model-invocation: true
---

# Definir la issue y la idea: $ARGUMENTS

Objetivo: reglas que no cambien después, con los menos minutos posibles del mantenedor, que
conversa contigo en esta sesión.

## Antes de preguntar

- `gh api user --jq .login` debe devolver `miguelxr-agente`. Si no, para y dilo: publicarías
  con la cuenta de otra persona.
- Parte de `origin/main` recién descargado, en una rama y un worktree propios. Elimina el worktree
  al terminar, también si no hay PR.
- Si ya hay una PR abierta de `miguelxr-agente` con las reglas de esta issue, continúa en su rama.
- Contrasta la idea con `docs/domain-rules.md`, la fila de la issue en `docs/issues.md` y el código.
  Lo que ya responden no se pregunta. Si las reglas confirmadas bastan para especificar, di cuáles
  son y termina sin abrir ninguna PR.

## La conversación

- Haz una sola pregunta por mensaje, con una propuesta concreta y en palabras de quien usa el
  producto. Pregunta solo lo que notaría esa persona: un caso límite con una lectura razonable es
  de `/especificar`.
- **Contradicción:** si la idea choca con una regla confirmada, enséñala y pregunta cuál manda antes
  de seguir.
- **Sensaciones:** si la respuesta depende de cómo se siente (velocidad, ritmo, tamaño, dificultad),
  da a probar la regla actual y una o dos alternativas, como dice «Probar este proyecto» de
  `AGENTS.md`, y pregunta después con cuál se queda. Solo se confirma sin probar si el mantenedor lo
  decide expresamente; en ese caso, dilo en la PR.
- No escribas la especificación ni código del producto. Lo que escribas para probar no se sube ni se
  aprovecha después.

## Terminado

- Cada regla tiene valores concretos, se puede comprobar y consta como «Confirmada». Cambia la que ya
  exista en lugar de añadir otra que la contradiga.
- Antes de publicar, has enseñado el texto exacto y el mantenedor ha dicho que sí.
- La PR está abierta contra `main`, con la plantilla, y solo cambia `docs/domain-rules.md` y, si hace
  falta, la fila de la issue en `docs/issues.md`. Si continúas una que ya tiene la especificación, no
  la toques. En «Issue:» pone el número y el título de la issue, con `Part of ARC-<número>` como
  enlace. Cuenta qué se probó y qué especificaciones de `main` quedan desfasadas.
- `validar` está en verde. `controles` queda en rojo y solo dice que falta la especificación; si la PR
  ya la tenía, queda en verde, pero hay que revisarla.

Responde con el enlace y el siguiente paso: `/especificar <número>` en otra sesión, que completa esta
misma PR. No se fusiona antes.
