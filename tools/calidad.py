"""Comprueba que el código es simple y que nadie apaga los avisos de Godot. Lo ejecuta check.py.

Uso: python tools/calidad.py [carpeta del proyecto, dentro de un repositorio de git]

Los avisos de Godot los exige project.godot; aquí solo se comprueba que siguen encendidos.
"""

import posixpath
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from gdtoolkit.parser import parser
from lark import Token, Tree
from lark.exceptions import LarkError

from check import ROOT, SOURCES, TEXT_OR_COMMENT

# --- Límites: el máximo permitido y qué hacer si se pasa. Si uno salta, se reparte el código ---

LIMITS = {
    # Uno, más uno por cada condición: if, bucle, rama de match, and y or. Hoy el máximo es 6; cada
    # camino pide su test.
    "complejidad": (7, "saca una parte a otra función"),
    # Del cuerpo, sin comentarios ni líneas vacías. Hoy 13 en el juego y 16 en los tests: se lee
    # sin desplazar la pantalla.
    "líneas de código": (20, "saca una parte a otra función"),
    # Niveles de sangría, con el cuerpo como primero. Hoy 3: un bucle con un if dentro.
    "anidamiento": (3, "sal antes con return o saca el bloque interior a otra función"),
    # Hoy 5, en PlayerMotion.next_position.
    "argumentos": (5, "agrupa los que van juntos o reparte la función"),
    # Hoy 136, en scenes/main.gd. Un archivo mayor suele tener más de un propósito.
    "líneas del archivo": (150, "mueve una responsabilidad a otra clase"),
    # Hoy 10, en scenes/main.gd, que es quien une las piezas. Más es saber demasiado de las demás.
    "clases usadas": (10, "agrupa en otra clase las que trabajan juntas"),
    # Una ficha es un nombre, un número, un texto o un signo. 50 son unas 6 líneas: con menos
    # coinciden trozos que solo se parecen.
    "fichas seguidas repetidas": (50, "deja una sola copia en una función común"),
}

# Lo que ya superaba un límite al crear este control: (medida, sitio) y su valor. No se añade nada:
# solo se baja el valor o se quita la línea.
KNOWN = {
    # Un bucle dentro de otro, con un if: carga cada archivo de cada carpeta.
    ("anidamiento", "tests/integration/test_project_loads.gd test_all_scripts_and_scenes_load"): 4,
    # La misma preparación: la escena, dónde van las monedas y before_each.
    ("fichas seguidas repetidas",
     "tests/integration/test_coins.gd tests/integration/test_invulnerability.gd"): 74,
    ("fichas seguidas repetidas", "tests/integration/test_coins.gd tests/integration/test_pause.gd"): 81,
}

# --- Avisos de Godot y nombres del motor ---

# Los de Godot 4.7.2 menos tres: inferred_declaration (untyped_declaration ya obliga a poner tipo),
# return_value_discarded (salta con cada connect) y unsafe_call_argument (falla con assert_eq).
WARNINGS = set("""
    assert_always_false assert_always_true confusable_capture_reassignment confusable_identifier
    confusable_local_declaration confusable_local_usage confusable_temporary_modification
    constant_used_as_function deprecated_keyword empty_file enum_variable_without_default
    function_used_as_property get_node_default_without_onready incompatible_ternary
    inference_on_variant int_as_enum_without_cast int_as_enum_without_match integer_division
    missing_await missing_tool narrowing_conversion native_method_override onready_with_export
    property_used_as_function redundant_await redundant_static_unload shadowed_global_identifier
    shadowed_variable shadowed_variable_base_class standalone_expression standalone_ternary
    static_called_on_instance unassigned_variable unassigned_variable_op_assign unreachable_code
    unreachable_pattern unsafe_cast unsafe_method_access unsafe_property_access unsafe_void_return
    untyped_declaration unused_local_constant unused_parameter unused_private_class_variable
    unused_signal unused_variable
""".split())
# Ya son un error de fábrica: el editor borra su línea de project.godot al guardar.
ERRORS_BY_DEFAULT = {"get_node_default_without_onready", "inference_on_variant",
                     "native_method_override", "onready_with_export"}
# Archivos que cambian la configuración sin que se vea en project.godot ni en las herramientas.
HIDDEN_CONFIG = ("override.cfg", "gdlintrc", ".gdlintrc", "gdformatrc", ".gdformatrc")
# Funciones que llama el motor o GUT, no nuestro código.
CALLED_OUTSIDE = re.compile(
    r"test_\w+|(before|after)_(each|all)|_(init|static_init|ready|process|physics_process|input|unhandled_input|unhandled_key_input|"
    r"shortcut_input|gui_input|enter_tree|exit_tree|draw|notification|to_string|get|set|"
    r"get_property_list|get_minimum_size|get_configuration_warnings|integrate_forces)")
PRINT = set("print print_debug print_rich print_stack print_verbose printerr printraw prints printt".split())
CALL_BY_TEXT = set("Callable call call_deferred call_group call_group_flags callv connect disconnect "
                   "emit_signal has_method is_connected".split())
FIND_NODE = set("get_node get_node_or_null find_child find_children find_parent get_nodes_in_group "
                "get_first_node_in_group".split())
CREATE = {"new", "instantiate", "duplicate", "add_child"}
FILES = {"FileAccess", "DirAccess", "ConfigFile", "ResourceSaver"}

BLOCKS = {"if_branch", "elif_branch", "else_branch", "while_stmt", "for_stmt", "for_stmt_typed",
          "match_branch", "guarded_match_branch"}
CONDITIONAL = {"if_branch", "elif_branch", "else_branch", "match_branch", "guarded_match_branch"}
# Suman un camino. Las ramas de match se cuentan aparte: la que recoge el resto no es una condición.
DECISIONS = {"if_branch", "elif_branch", "while_stmt", "for_stmt", "for_stmt_typed", "guarded_match_branch"}
DECISION_WORDS = {"if", "and", "&&", "or", "||"}
TOKEN = re.compile(rf"(?P<skip>\s+)|{TEXT_OR_COMMENT.pattern}|\w+|.", re.DOTALL)


@dataclass(frozen=True)
class Measure:
    name: str
    place: str  # Identifica el sitio en KNOWN. No lleva la línea, que se mueve.
    shown: str  # El sitio con su línea, para quien lee el aviso.
    value: int


# --- Lectura de GDScript ---


def trees(node: Tree, *kinds: str) -> list[Tree]:
    return [tree for tree in node.iter_subtrees_topdown() if tree.data in kinds]


def called(call: Tree) -> str:
    """Nombre de la función: «b» en b() y en a.b()."""
    target = call.children[0]
    return str(target.children[-1] if isinstance(target, Tree) else target)


def literal(node: Tree | Token) -> str | None:
    """El contenido de un texto; None si no lo es."""
    if isinstance(node, Tree) and node.data in ("string", "string_name", "rstring", "node_path"):
        inner = node.children[0]
        return literal(inner) if isinstance(inner, Tree) else inner.lstrip("r").strip("\"'")
    return None


def calls(node: Tree) -> list[tuple[str, list, Tree]]:
    return [(called(call), call.children[1:], call)
            for call in trees(node, "standalone_call", "getattr_call")]


def depth(node: Tree | Token) -> int:
    if not isinstance(node, Tree):
        return 0
    return (node.data in BLOCKS) + max(map(depth, node.children), default=0)


def complexity(function: Tree) -> int:
    """Complejidad ciclomática. Lo que hay en una lambda cuenta en la función que la contiene."""
    found = 1
    for node in function.iter_subtrees_topdown():
        found += node.data in DECISIONS
        if node.data in ("match_branch", "guarded_match_branch"):
            pattern = node.children[0].children[0]
            found += getattr(pattern, "data", "") not in ("wildcard_pattern", "var_capture_pattern")
        # Un nodo puede llamarse «if» en una ruta: entonces es un NAME.
        found += sum(isinstance(child, Token) and child.type != "NAME" and child in DECISION_WORDS
                     for child in node.children)
    return found


def functions(tree: Tree) -> list[tuple[str, Tree]]:
    """Las funciones y el código de set y get, que se llama «variable.set»."""
    found = [(str(function.children[0].children[0]), function) for function in trees(tree, "func_def")]
    for parent in tree.iter_subtrees_topdown():
        for variable, node in zip(parent.children, parent.children[1:]):
            if isinstance(node, Tree) and node.data == "property_body_def":
                name = next(variable.scan_values(lambda child: isinstance(child, Token)))
                found += [(f"{name}.{accessor.children[0]}", accessor)
                          for accessor in trees(node, "property_custom_setter", "property_custom_getter")]
    return found


def body_of(function: Tree) -> list[Tree]:
    return [child for child in function.children[1:]
            if isinstance(child, Tree) and child.data != "property_custom_getter_args"]


class Script:
    def __init__(self, path: str, text: str):
        self.path, self.text = path, text
        self.tree = parser.parse(text, gather_metadata=True)
        for name, function in functions(self.tree):
            if not body_of(function):
                raise ValueError(f"{name}() está vacía")
        # Sin comentarios ni contenido de los textos, y con cada línea en su sitio.
        self.code = TEXT_OR_COMMENT.sub(
            lambda match: re.sub(r"[^\n]", "", match[0]) if match[1] is None
            else '"' + "\n" * match[0].count("\n") + '"', text)
        self.functions = {str(function.children[0].children[0]): function
                          for function in trees(self.tree, "func_def")}

    @cached_property
    def words(self) -> Counter:
        return Counter(re.findall(r"\w+", self.code))

    def comments(self) -> list[tuple[int, str, bool]]:
        """Línea, contenido y si ocupa la línea entera."""
        return [(self.text.count("\n", 0, match.start()) + 1, match[0],
                 not self.text[:match.start()].rpartition("\n")[2].strip())
                for match in TEXT_OR_COMMENT.finditer(self.text) if match[1] is None]

    def tokens(self) -> list[tuple[str, int]]:
        found, line = [], 1
        for match in TOKEN.finditer(self.text):
            if not match["skip"] and not match[0].startswith("#"):
                found.append((match[0], line))
            line += match[0].count("\n")
        return found


# --- Medidas con límite ---


def function_measures(script: Script) -> list[Measure]:
    lines, found = script.code.split("\n"), []
    for name, function in functions(script.tree):
        header, body = function.children[0], body_of(function)
        indent = re.match(r"\s*", lines[function.meta.line - 1])[0]
        body_lines = [line for line in lines[body[0].meta.line - 1:function.meta.end_line]
                      if line.strip() and re.match(r"\s*", line)[0] > indent]
        # set y get tienen una palabra en lugar de cabecera, y sus argumentos son fijos.
        arguments = [child for child in trees(header, "func_args")[0].children
                     if child.data != "trailing_comma"] if isinstance(header, Tree) else []
        shown = f"{script.path}:{function.meta.line}: {name}()"
        found += [Measure(kind, f"{script.path} {name}", shown, value) for kind, value in [
            ("complejidad", complexity(function)),
            ("líneas de código", len(body_lines)),
            ("anidamiento", 1 + max(map(depth, body))),
            ("argumentos", len(arguments)),
        ]]
    return found


def repeated(scripts: list[Script]) -> list[Measure]:
    """Una medida por pareja de archivos: las fichas del segundo que ya están en el primero."""
    size = LIMITS["fichas seguidas repetidas"][0] + 1
    tokens = [script.tokens() for script in scripts]
    seen = defaultdict(list)
    for file, content in enumerate(tokens):
        words = [word for word, _ in content]
        for start in range(len(words) - size + 1):
            seen[tuple(words[start:start + size])].append((file, start))
    copies: dict[tuple[int, int], dict[int, int]] = defaultdict(dict)
    for places in seen.values():
        (file, start), *others = places
        for other, position in others:
            if other != file or position >= start + size:
                for offset in range(size):
                    copies[file, other].setdefault(position + offset, start + offset)
    found = []
    for (first, second), positions in copies.items():
        position, start = min(positions.items())
        a, b = scripts[first].path, scripts[second].path
        found.append(Measure("fichas seguidas repetidas", f"{a} {b}",
                             f"{b}:{tokens[second][position][1]} y {a}:{tokens[first][start][1]}",
                             len(positions)))
    return found


# --- Relaciones entre archivos ---


class Project:
    def __init__(self, files: dict[str, str]):
        self.files = files
        self.scripts, self.unreadable = [], []
        for path, text in files.items():
            if path.endswith(".gd"):
                try:
                    self.scripts.append(Script(path, text))
                except (LarkError, ValueError) as error:
                    self.unreadable.append(f"{path}: gdtoolkit no puede analizarlo: {str(error).splitlines()[0]}")
        self.game = [script for script in self.scripts if not script.path.startswith("tests/")]
        self.tests = [script for script in self.scripts if script.path.startswith("tests/")]
        self.scenes = {path: text for path, text in files.items() if path.endswith((".tscn", ".tres"))}
        self.classes = {str(node.children[-1] if node.data == "classname_stmt" else node.children[1]): script.path
                        for script in self.game
                        for node in trees(script.tree, "classname_stmt", "classname_extends_stmt")}
        # Godot también guarda las rutas como uid://.
        self.uids = {text.strip(): path.removesuffix(".uid")
                     for path, text in files.items() if path.endswith(".uid")}
        for path, text in self.scenes.items():
            if match := re.match(r'\[gd_\w+ [^\n]*?\buid="([^"]+)"', text):
                self.uids[match[1]] = path

    def find(self, text: str, origin: str) -> set[str]:
        # Si no empieza por res://, la ruta parte de la carpeta del archivo que la nombra.
        path = self.uids.get(text) or posixpath.normpath(
            text.removeprefix("res://") if "://" in text else f"{posixpath.dirname(origin)}/{text}")
        return {path} & self.files.keys()

    def needs(self, script: Script) -> set[str]:
        """Archivos sin los que no carga: las clases que nombra y lo que precarga."""
        found = {path for name, path in self.classes.items() if name in script.words}
        texts = [literal(node) for extends in trees(script.tree, "extends_stmt", "classname_extends_stmt")
                 for node in extends.children]
        texts += [literal(arguments[0]) for name, arguments, _ in calls(script.tree)
                  if name in ("load", "preload") and arguments]
        return found.union(*(self.find(text, script.path) for text in texts if text)) - {script.path}

    def scene_needs(self, path: str) -> set[str]:
        return set().union(*(self.find(text, path) for text in re.findall(
            r'^\[ext_resource [^\n]*?\bpath="([^"]+)"', self.scenes[path], re.MULTILINE)))

    def cycles(self) -> list[list[str]]:
        graph = {script.path: self.needs(script) for script in self.game}
        graph |= {path: self.scene_needs(path) for path in self.scenes}
        found, done = [], set()

        def visit(path: str, trail: list[str]) -> None:
            if path in trail:
                found.append([*trail[trail.index(path):], path])
            elif path not in done:
                for other in sorted(graph.get(path, ())):
                    visit(other, [*trail, path])
                done.add(path)

        for path in graph:
            visit(path, [])
        return found

    def unused_files(self) -> list[str]:
        """Lo que no se alcanza desde project.godot. Aquí cuenta cualquier ruta escrita en un texto."""
        graph = {script.path: self.needs(script).union(*(
            self.find(literal(node), script.path) for node in trees(script.tree, "string")))
            for script in self.game}
        graph |= {path: self.scene_needs(path) for path in self.scenes}
        pending = [path for text in re.findall(r'"\*?((?:res|uid)://[^"]+)"', self.files["project.godot"])
                   for path in self.find(text, "")]
        used = set()
        while pending:
            path = pending.pop()
            if path not in used:
                used.add(path)
                pending += graph.get(path, ())
        return sorted(graph.keys() - used)


# --- Lo que no puede aparecer ---


def looks_like_code(comment: str) -> bool:
    """Si, sin la almohadilla, sería una instrucción completa. Una frase no se puede analizar."""
    text = comment.lstrip("# \t").rstrip()
    if text.startswith(("func ", "static func ")):
        return text.endswith(":")
    try:
        tree = parser.parse(f"func f():\n\t{text}{' pass' if text.endswith(':') else ''}\n")
    except LarkError:
        return False
    statement = tree.children[0].children[-1]
    if statement.data == "expr_stmt":
        # «Nota (algo)» es una frase; «nota(algo)», una llamada.
        inner = statement.children[0].children[0]
        return isinstance(inner, Tree) and (inner.data in ("assnmnt_expr", "await_expr") or (
            inner.data in ("standalone_call", "getattr_call") and " (" not in text))
    return statement.data in ("func_var_stmt", "const_stmt", "if_stmt", "while_stmt", "for_stmt",
                              "for_stmt_typed") or statement.data == "return_stmt" and bool(statement.children)


def common_bans(script: Script) -> list[tuple[int, str]]:
    """En el juego y en los tests."""
    found = [(node.meta.line, "@warning_ignore apaga un aviso: corrige lo que avisa")
             for node in trees(script.tree, "annotation")
             if node.children[0].startswith("warning_ignore")]
    for line, comment, whole_line in script.comments():
        if re.search(r"\bgd(lint|format)\s*:", comment):
            found.append((line, "el comentario apaga gdlint o gdformat: corrige lo que avisan"))
        elif whole_line and not comment.startswith("##") and looks_like_code(comment):
            found.append((line, "código comentado: bórralo; git guarda el anterior"))
    for name, arguments, call in calls(script.tree):
        if name in PRINT and call.data == "standalone_call":
            found.append((call.meta.line, f"{name}() es un resto de depuración: bórralo"))
        # Un Callable puede recibir un texto; el nombre de una función va en minúsculas y sin espacios.
        if name in CALL_BY_TEXT and any(re.fullmatch(r"[a-z_]\w*", literal(argument) or "")
                                        for argument in arguments[:3]):
            found.append((call.meta.line, f"{name}() con el nombre en un texto: usa la función o la "
                                          "señal directamente, para que Godot la compruebe"))
    return found


def game_bans(script: Script) -> list[tuple[int, str]]:
    outside = "sale de su escena: avisa con una señal y que actúe quien la contiene"
    found = [(node.meta.line, "static var es estado global: guárdalo en el objeto que lo usa")
             for node in trees(script.tree, "static_class_var_stmt")]
    constants = {id(call) for const in trees(script.tree, "const_stmt") for _, _, call in calls(const)}
    for name, _, call in calls(script.tree):
        if name in ("get_parent", "find_parent"):
            found.append((call.meta.line, f"{name}() {outside}"))
        elif name == "load" and call.data == "standalone_call":
            found.append((call.meta.line, "load() detiene la partida: usa una constante con preload()"))
        elif name == "preload" and id(call) not in constants:
            found.append((call.meta.line, "preload() fuera de una constante: llévalo a una arriba"))
    own_owner = re.search(r"\bvar owner\b|[(,]\s*owner\s*:", script.code)
    for node in script.tree.iter_subtrees_topdown():
        names = [child for child in node.children if isinstance(child, Token)]
        found += [(name.line, f"owner {outside}") for name in names if name == "owner" and not own_owner]
        found += [(name.line, "ResourceLoader carga durante la partida: usa una constante con preload()")
                  for name in names if name == "ResourceLoader"]
        if node.data == "getattr" and "get_tree" in map(str, node.children[0].children
                                                        if isinstance(node.children[0], Tree) else ()):
            found += [(name.line, f"get_tree().{name} {outside}")
                      for name in names if name in ("root", "current_scene")]
        # Con extensión es un archivo, no un nodo.
        if node.data == "string" and re.search(r"^(?!.*\.\w+$)(.*/)?\.\.(/|$)|^/root(/|$)", literal(node)):
            found.append((node.meta.line, f"la ruta {node.children[0]} {outside}"))
    return found


def frame_bans(script: Script) -> list[tuple[int, str]]:
    """Trabajo caro que se repite en cada fotograma.

    Crear o escribir dentro de un if se toma por una acción puntual, y no se sigue a las funciones
    que se llaman desde él. Buscar un nodo nunca hace falta: se avisa también dentro de un if.
    """
    found, visited = [], set()

    def visit(node: Tree | Token, conditional: bool) -> None:
        # El contenido de una lambda no se ejecuta aquí.
        if not isinstance(node, Tree) or node.data == "lambda":
            return
        problem = "busca un nodo" if node.data in ("get_node", "unique_node_path") else ""
        if node.data in ("standalone_call", "getattr_call"):
            name = called(node)
            target = node.children[0].children if node.data == "getattr_call" else [""]
            if name in FIND_NODE:
                problem = "busca un nodo"
            elif not conditional and name in CREATE:
                problem = "crea un objeto o añade un nodo"
            elif not conditional and str(target[0]) in FILES:
                problem = "usa un archivo"
            if not conditional and (node.data == "standalone_call" or target[0] == "self" and len(target) == 3):
                follow(name)
        if problem:
            found.append((node.meta.line, f"{problem} en cada fotograma: hazlo una vez, en @onready, "
                                          "en _ready() o cuando ocurra lo que lo pide"))
        for position, child in enumerate(node.children):
            # La condición de un if se evalúa siempre; lo que hay dentro, no.
            is_condition = position == 0 and node.data in ("if_branch", "elif_branch")
            visit(child, conditional or node.data in CONDITIONAL and not is_condition)

    def follow(name: str) -> None:
        if name in script.functions and name not in visited:
            visited.add(name)
            visit(script.functions[name], False)

    follow("_process")
    follow("_physics_process")
    return found


def unused_functions(project: Project) -> list[str]:
    """Que la use un test basta: a veces el juego la necesita en la PR siguiente."""
    defined = [(str(function.children[0].children[0]), f"{script.path}:{function.meta.line}")
               for script in project.scripts for function in trees(script.tree, "func_def")]
    uses = sum((script.words for script in project.scripts), Counter())
    uses.update(re.findall(r'\bmethod="(\w+)"', "\n".join(project.scenes.values())))
    uses.subtract(name for name, _ in defined)
    return [f"{line}: nadie llama a {name}(): bórrala" for name, line in defined
            if not uses[name] and not CALLED_OUTSIDE.fullmatch(name)]


def settings_problems(files: dict[str, str]) -> list[str]:
    settings = files["project.godot"]
    lines = re.findall(r"^gdscript/warnings/.*", settings, re.MULTILINE)
    expected = {f"gdscript/warnings/{name}=2": name for name in sorted(WARNINGS)}
    problems = [f"project.godot: falta {line}: cada aviso de Godot debe ser un error"
                for line, name in expected.items() if line not in lines and name not in ERRORS_BY_DEFAULT]
    problems += [f"project.godot: sobra {line}: apaga avisos o cambia dónde se miran"
                 for line in lines if line not in expected]
    if re.search(r"^\[autoload\]\s+[^\[\s]", settings, re.MULTILINE):
        problems.append("project.godot: un autoload es estado global: crea el objeto en la escena que lo usa")
    return problems + [f"{name}: cambia la configuración sin que se vea: bórralo"
                       for name in HIDDEN_CONFIG if name in files]


# --- Resultado ---


def measures(project: Project) -> list[Measure]:
    found = [measure for script in project.scripts for measure in function_measures(script)]
    for script in project.game:
        found.append(Measure("líneas del archivo", script.path, script.path, len(script.text.splitlines())))
        used = [path for path in project.needs(script) if path.endswith(".gd")]
        found.append(Measure("clases usadas", script.path, script.path, len(used)))
    return found + repeated(project.scripts)


def limit_problems(found: list[Measure], known: dict[tuple[str, str], int]) -> list[str]:
    problems, pending = [], dict(known)
    for measure in found:
        limit, advice = LIMITS[measure.name]
        if measure.value <= limit:
            continue
        accepted = pending.pop((measure.name, measure.place), limit)
        text = f"{measure.shown}: {measure.name}: {measure.value}"
        if measure.value > accepted:
            problems.append(f"{text}, máximo {accepted}: {advice}")
        elif measure.value < accepted:
            problems.append(f"{text}, antes {accepted}: ha mejorado; baja su valor en KNOWN")
    return problems + [f"{place}: {name}: ya cumple el límite; quítalo de KNOWN" for name, place in pending]


def problems_in(files: dict[str, str], known: dict[tuple[str, str], int]) -> list[str]:
    project = Project(files)
    problems = settings_problems(files) + project.unreadable + limit_problems(measures(project), known)
    for script in project.scripts:
        bans = common_bans(script)
        if script in project.game:
            bans += game_bans(script) + frame_bans(script)
        problems += [f"{script.path}:{line}: {text}" for line, text in sorted(set(bans))]
    problems += [f"{path}: fuera de {', '.join(SOURCES)} no lo mira ningún control: llévalo a una de ellas"
                 for path in files if path.endswith((".gd", ".tscn", ".tres"))
                 and path.split("/")[0] not in SOURCES]
    problems += [f"{path}:{text.count(chr(10), 0, match.start()) + 1}: script dentro de la escena: "
                 "llévalo a su archivo .gd" for path, text in project.scenes.items()
                 for match in re.finditer(r'^\[sub_resource type="GDScript"', text, re.MULTILINE)]
    problems += [f"{' → '.join(cycle)}: dependencia en círculo: que una avise a la otra con una señal"
                 for cycle in project.cycles()]
    problems += [f"{path}: no se usa en el juego: bórralo" for path in project.unused_files()]
    return problems + unused_functions(project)


def read_files(root: Path) -> dict[str, str]:
    # Con git no entran las copias de otras ramas ni lo que genera Godot. Lo nuevo sin añadir, sí.
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            cwd=root, check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout
    paths = [root / name for name in sorted(set(listed.split("\0")))
             if name.endswith((".gd", ".tscn", ".tres", ".uid")) and not name.startswith("addons/")
             and (root / name).exists()]
    paths += [root / name for name in ("project.godot", *HIDDEN_CONFIG) if (root / name).exists()]
    return {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8") for path in paths}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    problems = problems_in(read_files(Path(sys.argv[1]) if sys.argv[1:] else ROOT), KNOWN)
    for problem in problems:
        print(f"  - {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
