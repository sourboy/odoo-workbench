"""Session-only guided console. All actions use the same local engines as the CLI."""
from pathlib import Path
import shlex

from ..cli_help import menu as help_menu
from ..console import clean, select_option, wordmark
from ..operations import engine
from ..operations.context import Project, project_at, destination
from ..panel import collect_panel_data
from .desk_actions import perform, render_snapshot
from ..sources import series
from ..workbench_state import allowed
from .project_picker import configured_projects

LEVELS = {"1": "Sin programación", "2": "Junior", "3": "Semisenior", "4": "Senior"}


def choose_project():
    rows = configured_projects()
    paths = [Path.cwd(), *(Path(row["root"]) for row in rows)]
    choices = [(str(i + 1), clean(p.name or p) + (" · actual" if not i else " · " + rows[i-1]["series"]))
               for i, p in enumerate(paths)]
    other = str(len(paths) + 1)
    choices.extend([(other, "Otra carpeta"), ("0", "Volver")])
    while True:
        key = select_option("Proyecto", choices, "Proyecto › ")
        if key in ("", "0", "v"):
            return None
        if key in (other, "r"):
            value = input("Carpeta del proyecto › ").strip()
            return project_at(value) if value else None
        if key in dict(choices):
            return project_at(paths[int(key) - 1])
        print("Elige un número de la lista.")


SHORTCUTS = {"9": "b", "10": "p", "11": "n", "12": "m", "13": "i", "14": "g"}


def choose_action(level):
    entries = dict(options(level))
    numbered = [(key, entries[key]) for key in "12345678"]
    numbered.extend((number, entries[key]) for number, key in SHORTCUTS.items() if key in entries)
    numbered.append(("0", "Salir"))
    value = select_option("¿Qué quieres hacer hoy?", numbered, "Número + Enter › ")
    return SHORTCUTS.get(value, value)


def options(level):
    items = [("1", "Ver estado del proyecto"), ("2", "Planificar una funcionalidad"),
             ("3", "Diseñar o revisar una página web"), ("4", "Encontrar un problema"),
             ("5", "Revisar seguridad"), ("6", "Comprobar si hay pruebas"),
             ("7", "¿Se puede entregar?"), ("8", "Consultar guías locales")]
    if level != "1":
        items[1] = ("2", "Crear un módulo paso a paso" if level == "2" else "Crear módulo")
        items[3] = ("4", "Revisar código" if level == "2" else "Revisar código o comparar cambios")
        items[6] = ("7", "Analizar entrega y riesgos")
    if level != "1" and not allowed("create"):
        items[1] = ("2", "Planificar una funcionalidad")
    if level in ("3", "4"):
        items.append(("i", "Impacto frente a la versión anterior"))
    if level == "4":
        items.append(("g", "Grafo de dependencias"))
    return items + [("b", "Abrir panel visual"), ("p", "Cambiar proyecto"), ("n", "Cambiar nivel"),
                    ("m", "Manual y ayuda"), ("0", "Salir")]


def action(key, level, project, command):
    root, folder, version = project
    version = series(version)

    def run(name, *args):
        argv = [name, *map(str, args), "-v", version, "--text"]
        if name != "panel":
            argv.append("--no-input")
        if level != "1":
            print(clean(shlex.join(["odoo-workbench", *argv])))
        command.main(args=argv, prog_name="odoo-workbench", standalone_mode=True)

    if key in ("1", "6") or (level == "1" and key in ("4", "5", "7")):
        if key == "5":
            text = perform(key, project, None, level)
        else:
            snapshot = collect_panel_data(Project(*project).panel_target, version)
            text = render_snapshot(snapshot, key, {}, technical=key == "1" and level != "1")
        print(clean(text))
    elif key == "b":
        target = Project(*project).panel_target
        run("panel", target, "--serve", "--open", "--port", "0", *(["--executive"] if level == "1" else []))
    elif key == "2" and level != "1" and allowed("create"):
        name = input("Nombre sin espacios, por ejemplo entregas_demo › ").strip()
        dest = destination(folder, name)
        engine.execute("scaffold", dest, version, dry_run=True)
        print("Se creará la estructura inicial del módulo. No se instalará en Odoo.")
        if input(f"¿Crear {clean(dest)}? [s/N] › ").lower() in ("s", "si", "sí"):
            run("new", dest)
        else:
            print("Cancelado. No se creó el módulo.")
    elif key in ("2", "3", "8"):
        if key == "3":
            mode = select_option("Sitio web", [("1", "Diseñar"), ("2", "Revisar archivos del proyecto")], "Opción › ")
            if mode == "2":
                print(clean(perform("webcheck", project, None, level)))
                return
            if mode != "1":
                return
        task = input("¿Qué necesitas? › ").strip()
        if task.startswith("-"):
            print("Escribe una descripción sin guion inicial.")
        elif task:
            if key == "3":
                run("ux", "Sitio web " + task)
            else:
                run("plan" if key == "2" else "search", task)
    elif key in ("4", "7", "i"):
        before = input("Carpeta anterior para comparar (Enter para omitir) › ").strip() if level != "2" else ""
        if before:
            previous = project_at(before)[1]
            if previous == folder:
                raise ValueError("Elige una copia anterior diferente.")
            run("impact" if key == "i" else "analyze", folder, "--before", previous)
        elif key != "i":
            run("review" if key == "4" else "analyze", folder)
    elif key == "g":
        run("graph", "build", folder)
    elif key == "5":
        run("security", folder)


def start(command, *, show_logo=True):
    if show_logo:
        print(wordmark())
    level = None
    project = None
    try:
        while True:
            try:
                if not level:
                    choice = select_option("¿Cómo quieres trabajar?", [*LEVELS.items(), ("0", "Salir")], "Nivel › ")
                    if choice in ("", "0"):
                        return
                    if choice not in LEVELS:
                        print("Elige un nivel del 1 al 4.")
                        continue
                    level = choice
                    if not project:
                        try:
                            detected = project_at(Path.cwd())
                            project = detected if detected[2] else None
                        except (ValueError, OSError):
                            project = None
                if project:
                    root, folder, version = project
                    print(clean(f"{LEVELS[level]} · Odoo {version} · {root}"))
                else:
                    print(f"{LEVELS[level]} · Sin proyecto seleccionado · 10 para elegir")
                key = choose_action(level)
                if key in ("", "0"):
                    return
                if key == "n":
                    level = None
                elif key == "m":
                    help_menu(command)
                elif key in dict(options(level)):
                    if key == "p" or not project:
                        selected = choose_project()
                        if not selected:
                            continue
                        root, folder, version = selected
                        if not version:
                            value = input("Versión de Odoo (ejemplo 19, Enter para volver) › ").strip()
                            if not value:
                                continue
                            version = series(value)
                        project = Project(root, folder, version)
                        if key == "p":
                            continue
                    try:
                        action(key, level, project, command)
                    except KeyboardInterrupt:
                        print("\nVolviendo al menú.")
                else:
                    print("Elige una opción de la lista.")
            except (OSError, ValueError) as exc:
                print(clean(exc))
            except SystemExit:
                # The nested CLI has printed its diagnostic. Keep the session open.
                continue
    except (KeyboardInterrupt, EOFError):
        print()
