# Arcade de monedas

Arcade de una pantalla en Godot 4.7.2 y banco de pruebas de la software factory.
De momento contiene solo un jugador que se mueve con las flechas.

## Preparar tu equipo (Windows)

1. Instala Python 3.12 o posterior y Godot 4.7.2 (versión estándar, no .NET).
2. En PowerShell, dentro de esta carpeta:

       pip install -r requirements-dev.txt
       setx GODOT "C:\ruta\a\Godot_v4.7.2-stable_win64_console.exe"

3. Abre una terminal nueva y ejecuta `python tools/check.py`. Todas las comprobaciones deben
   salir con `OK`.
4. Abre `project.godot` con Godot y pulsa F5 para jugar.

## Preparar GitHub

1. Cambia `TU-USUARIO` en `.github/CODEOWNERS`.
2. Crea un repositorio público vacío y sube el proyecto a `main`.
3. En Settings > General, desactiva Issues.
4. Espera a que el CI termine en verde una vez.
5. En Settings > Rules > Rulesets, crea una regla activa para `main`:
   - exigir pull request con 1 aprobación, descartando las aprobaciones antiguas si hay cambios;
   - exigir la revisión de Code Owners;
   - exigir los checks `validar` y `controles`. El segundo solo se ejecuta en las PR y aparece en
     la lista después de la primera;
   - bloquear force push y borrado.
6. Añade tu rol de administrador a la lista de excepciones, solo para pull requests. GitHub no
   te deja aprobar tus propias PR, así que sin esto no podrías fusionar las issues 1 a 3.
7. Cuando llegue la fase 2, invita a la cuenta del agente con permiso de escritura, nunca de
   administrador.
8. Para exigir los informes de `/revisar` y `/verificar`, crea una GitHub App que solo pueda leer el
   código y leer y escribir en las pull requests, instálala en el repositorio y pon su nombre en
   `VERIFIER`, en `tools/tecnologia.py`. Cuando el flujo que ejecuta `tools/verificado.py` esté en `main` y
   haya publicado el estado `verificado` una vez, añádelo a los checks de la regla con GitHub Actions como
   origen: si vale cualquiera, la cuenta del agente podría ponerlo en verde.

## Comprobar que los controles funcionan

En una rama, cambia el `140.0` de `tests/unit/test_player_motion.gd` por `141.0` y abre una PR.
El check `validar` debe fallar. `controles` también: la PR no tiene especificación. Ciérrala sin
fusionar.

`addons/gut` es GUT 9.7.1, con licencia MIT.
