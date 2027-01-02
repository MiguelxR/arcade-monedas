"""Calcula el veredicto de /revisar, escribe su informe y lo publica en la PR.

Uso: python tools/revision.py <número de PR> <commit revisado> <respuestas.toml> [--mostrar]

Quien revisa una especificación responde por los cinco criterios (E-N) de la skill y por cada regla
(R-N) de la issue, como está en la PR. El veredicto no se escribe: sale de las respuestas. El archivo
se guarda fuera del repositorio. Entre ''' cabe cualquier texto, también de varias líneas:

    observaciones = ['''Tres como máximo. Va antes que lo demás y se puede omitir.''']

    [[respuesta]]                 # Una por cada E-N.
    de = ["E-1"]
    cumple = "sí"                 # "sí", "no" o "sin comprobar"
    prueba = '''Con qué se ha comprobado o por qué no se ha podido.'''

    [[bloqueo]]                   # Uno, al menos, por cada "no".
    de = ["E-2"]
    donde = "ruta/archivo:12"     # Una línea que exista en el commit revisado.
    consecuencia = '''Qué pasaría si se construye así.'''
    correccion = '''Cómo corregirlo.'''

    [[respuesta]]
    de = ["R-1", "R-2"]           # Las reglas que comparten motivo, juntas.
    constancia = "probada"        # "no depende de sensaciones", "probada", "renuncia" o "sin probar"
    prueba = '''Por qué no depende, dónde consta o dónde se ha buscado.'''

Una regla «sin probar» bloquea por sí misma: no lleva [[bloqueo]].
"""

import re

import check_pr
import tecnologia
from veredicto import (BLOCKED, NO, PENDING, STATES, YES, answer_problems, assemble, cited_lines,
                       form_problems, heading, item, label, publish, refuse, start, text_lines, titled,
                       verdict)

# Qué pide cada uno está en la skill. Aquí, su nombre corto para el informe.
CRITERIA = {"E-1": "reglas", "E-2": "valores", "E-3": "pruebas", "E-4": "diseño", "E-5": "suposiciones"}
UNTESTED = "sin probar"
RECORDS = ("no depende de sensaciones", "probada", "renuncia", UNTESTED)


def fields_of(kind: str, table: dict) -> dict[str, tuple[str, ...]]:
    """Campos de una respuesta o de un bloqueo, con sus valores si no admiten cualquier texto."""
    if kind == "bloqueo":
        return {"de": tuple(CRITERIA), "donde": (), "consecuencia": (), "correccion": ()}
    if "E-" in str(table.get("de")):
        return {"de": (), "cumple": STATES, "prueba": ()}
    return {"de": (), "constancia": RECORDS, "prueba": ()}


def rules_of(issue: str, commit: str) -> list[str]:
    """Las reglas de la issue en ese commit, sin sus filas de otros documentos."""
    return [name for file in tecnologia.RULE_FILES
            for name in tecnologia.rules_in(file, check_pr.git("show", f"{commit}:{file}"), issue)[1]
            if re.fullmatch(r"R-\d+", name)]


def review_verdict(data: dict) -> str:
    untested = any(answer.get("constancia") == UNTESTED for answer in data["respuesta"])
    return BLOCKED if untested else verdict(data)


def report(data: dict, commit: str) -> str:
    blocks, criteria, rules, pending = [], [], [], []
    for block in data.get("bloqueo", []):
        name = block["de"][0]
        blocks += [item(f"`{block['donde']}` ({name} {CRITERIA[name]})"),
                   item(f"**Qué pasaría:** {block['consecuencia'].strip()}", 1),
                   item(f"**Cómo corregirlo:** {block['correccion'].strip()}", 1)]
    for answer in sorted(data["respuesta"], key=lambda answer: answer["de"]):
        proof = answer["prueba"].strip()
        if answer.get("constancia") == UNTESTED:
            blocks += [item(f"**{label(answer['de'])}, {UNTESTED}:** {proof}"),
                       item("**Cómo corregirlo:** que el mantenedor la pruebe o renuncie expresamente a "
                            "probarla, y que conste en la PR.", 1)]
        elif "constancia" in answer:
            rules.append(item(f"**{label(answer['de'])}, {answer['constancia']}:** {proof}"))
        else:
            name, state = answer["de"][0], ", no se cumple" if answer["cumple"] == NO else ""
            (pending if answer["cumple"] == PENDING else criteria).append(
                item(f"**{name} {CRITERIA[name]}{state}:** {proof}"))
    met = sum(answer.get("cumple") == YES for answer in data["respuesta"])
    return assemble(heading("revisar", review_verdict(data), commit), blocks, [
        "\n".join([f"**Criterios:** se cumplen {met} de {len(CRITERIA)}.", "", *criteria]),
        titled("Reglas", rules),
    ], data.get("observaciones", []), pending)


def main() -> None:
    arguments, pull, data = start(__doc__)
    issues = [found[1] for file in pull["files"] if (found := check_pr.SPEC_FILE.fullmatch(file["path"]))]
    if not issues:
        refuse(["la PR no cambia ningún specs/<número>/spec.md"])
    refuse(form_problems(data, fields_of))
    rules = [name for issue in issues for name in rules_of(issue, arguments.commit)]
    refuse(answer_problems(data, [*CRITERIA, *rules]))
    lines = text_lines(arguments.commit)
    refuse([f"bloqueo de {block['de'][0]}: «donde» no es una línea de un archivo del commit"
            for block in data.get("bloqueo", []) if cited_lines(block["donde"], lines) != [block["donde"]]])
    publish(arguments, review_verdict(data), report(data, arguments.commit))


if __name__ == "__main__":
    main()
