"""Spanish command reference derived from the same argument parsers as the CLI."""
import argparse
import difflib
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
import sys

from .console import Screen, select_option
from .agent_output import FORMATS, decision, serialize


GROUPS = {
    "Primeros pasos": "doctor install init setup menu docs workspace stack sources workflow",
    "Diseño y desarrollo": "plan design reuse ux scaffold guard",
    "Diagnóstico e impacto": "inspect panel probe debug graph impact risk analyze",
    "Seguridad y entrega": "verify validate-addon style review security maintain test preflight gate audit-compose",
    "Conocimiento e IA": "ask search read wiki learn update instructions tools call help",
}

EXAMPLES = {
    "doctor": "doctor --json", "setup": "setup --json", "menu": "menu",
    "instructions": "instructions", "tools": "tools",
    "ask": 'ask "Cómo agregar un campo calculado" -v 19',
    "install": "install --detected --dry-run",
    "init": "init . -v 19 --workflow bigdata --dry-run", "update": "update --dry-run",
    "help": "help workspace init", "docs": "docs vistas",
    "workspace": "workspace guide", "workspace hub": "workspace hub status",
    "workspace init": "workspace init tienda -v 19 --preview",
    "workspace list": "workspace list",
    "workspace check": "workspace check .", "workspace refresh": "workspace refresh .",
    "stack": "stack init ./addons -v 19", "stack init": "stack init ./addons -v 19",
    "stack lock": "stack lock ./addons", "stack check": "stack check ./addons",
    "stack dockerfile": "stack dockerfile ./addons",
    "sources": "sources ./fuentes", "workflow": 'workflow "Migrar de 17 a 19"',
    "plan": 'plan "Informe de ventas" -v 19 --operation report',
    "design": 'design "Exportar facturas" -v 19 --workflow bigdata --record-count 500000',
    "reuse": 'reuse "Conciliación bancaria" -v 18',
    "ux": 'ux "Facturas" -v 19 --view list --widget badge --field-type selection',
    "scaffold": "scaffold ./mi_modulo -v 19", "guard": "guard ./addons -v 19",
    "inspect": "inspect ./addons --full", "panel": "panel ./addons -v 19",
    "debug": 'debug "Error de acceso al imprimir" -v 18',
    "probe": "probe profile list",
    "probe profile": "probe profile list",
    "probe check": "probe check --url http://127.0.0.1:8069 --db demo --token-env ODOO_API_KEY",
    "probe modules": "probe modules --url http://127.0.0.1:8069 --db demo --token-env ODOO_API_KEY",
    "probe fields": "probe fields res.partner --url http://127.0.0.1:8069 --db demo --token-env ODOO_API_KEY",
    "probe view": "probe view res.partner --type form --url http://127.0.0.1:8069 --db demo --token-env ODOO_API_KEY",
    "probe search": "probe search res.partner --limit 5 --url http://127.0.0.1:8069 --db demo --token-env ODOO_API_KEY",
    "graph": "graph build ./addons -v 19", "impact": "impact ./addons -v 19 --base HEAD",
    "risk": "risk ./addons -v 18 --record-count 500000",
    "analyze": "analyze ./addons -v 19 --before ./anterior",
    "verify": "verify --model res.partner --field name --addon base -v 19",
    "validate-addon": "validate-addon ./mi_modulo -v 19",
    "review": "review ./addons -v 18", "security": "security ./addons -v 19 --strict",
    "style": "style ./addons -v 19 --strict",
    "maintain": "maintain i18n ./addons", "maintain i18n": "maintain i18n ./addons",
    "maintain upgrade": "maintain upgrade ./addons", "maintain snapshot": "maintain snapshot ./addons",
    "test": "test ./mi_modulo -v 19", "preflight": "preflight ./addons -v 19 --base HEAD",
    "gate": "gate ./addons -v 19 --json",
    "audit-compose": 'audit-compose --image "$IMAGEN" --platform linux/amd64 < compose.json',
    "search": 'search "Permisos multiempresa" -v 19', "read": "read views/odoo_reports -v 19",
    "wiki": "wiki check ./casos", "wiki check": "wiki check ./casos", "wiki index": "wiki index ./casos",
    "wiki search": 'wiki search ./casos -v 18 --query "permisos"',
    "wiki new": 'wiki new ./casos -v 19 --id reporte --title "Validar informe"',
    "learn": "learn status", "learn enable": "learn enable ./notas -v 19",
    "learn disable": "learn disable -v 19", "call": "call list_skills",
}

NOTES = {
    "ask": "Opcional y 100 % local (solo loopback Ollama). Fundamenta la respuesta en skills de Odoo Dev; usa --dry-run sin Ollama.",
    "install": "La CLI ya funciona. Sin opciones permite elegir guías. Las copias editadas se conservan.",
    "update": "Sin --apply solo muestra el estado. Actualiza primero la aplicación desde su origen de confianza.",
    "init": "Crea .odoo-dev-project.json sin rutas locales ni secretos. La opción -v tiene prioridad.",
    "graph": "Usa build RUTA para contar dependencias o impact SÍMBOLO RUTA para encontrar consumidores.",
    "analyze": "Lee código local. Las pruebas en Odoo y la autorización de entrega quedan pendientes.",
    "test": "Vista previa sin ejecución por defecto. Ejecuta únicamente código de confianza en el laboratorio.",
    "gate": "El ejemplo muestra los requisitos pendientes. La aprobación exige evidencia firmada en CI.",
    "workspace": "Conviven ambas opciones: proyecto directo ('workspace init . -v 19 --docker') y Hub multi-proyecto de Arquitecto ('workspace hub init ~/Odoo').",
    "learn": "La carpeta de notas es privada. Revisa la serie antes de habilitar el aprendizaje.",
    "maintain": "Vista previa por defecto. Solo opera en workspaces locales; --verify valida huellas SHA-256 sin tocar BD.",
    "stack": "Declara repositorios en odoo-stack.json, fija commits SHA en odoo-stack.lock.json y genera Dockerfile endurecido.",
    "probe": "Inspección estrictamente de solo lectura (XML-RPC 15–18 y JSON-2 19+). Nunca guarda secretos en disco.",
    "panel": "Visor web local 100 % de solo lectura en Owl 3 (Signals). Usa --serve en 127.0.0.1 o --export panel.html offline.",
    "style": "Comprueba convenciones OCA de Python, traducciones, XML y manifiesto sin ejecutar código.",
    "scaffold": "Crea una carpeta nueva. No instala el módulo en una base de datos.",
    "audit-compose": "Recibe el JSON de docker compose config --format json. IMAGEN debe incluir su digest.",
}

LABELS = {
    "format": "FORMATO", "agent": "CLIENTE", "path": "RUTA", "directory": "CARPETA", "task": "TAREA", "folder": "CARPETA",
    "symbol": "SÍMBOLO", "mode": "MODO", "name": "NOMBRE", "project_name": "NOMBRE", "skill": "SKILL",
    "arguments": "JSON", "odoo_version": "SERIE", "from_version": "ORIGEN", "topic": "TEMA",
    "record_count": "FILAS", "workflow": "FLUJO", "config": "ARCHIVO", "depth": "N",
    "before": "RUTA", "source": "RUTA", "base": "COMMIT", "from_source": "RUTA",
    "dashboard": "HTML", "obsidian": "BÓVEDA", "model": "MODELO", "method": "MÉTODO",
    "question": "PREGUNTA", "host": "URL", "timeout": "SEG",
    "profile": "PERFIL", "url": "URL", "db": "BD", ("token_" + "env"): "VAR_ENV", "login": "USUARIO",
    "protocol": "PROTO", "view_type": "TIPO", "domain": "DOMINIO", "fields": "CAMPOS", "limit": "N",
    "base_image": "IMAGEN", "output": "ARCHIVO", "lang": "IDIOMA", "addons": "ADDONS", "verify": "CARPETA",
    "hub_action": "ACCIÓN", "hub": "RUTA", "use_oca": "REPO", "export": "HTML",
    "field": "CAMPO", "view": "VISTA", "operation": "TIPO", "steps": "PASOS", "choose": "FLUJO",
}

HINTS = {
    "help": "Mostrar esta ayuda.", "json": "Salida estructurada para IA y automatizaciones.",
    "odoo_version": "Serie de Odoo, por ejemplo 18 o 19.0.",
    "task": "Objetivo o síntoma. Usa comillas si contiene espacios.",
    "path": "Carpeta del proyecto o del módulo.", "folder": "Raíz de una fuente o de varias versiones.",
    "record_count": "Número estimado de registros. Cero indica volumen desconocido.",
    "config": "Preferencias de trabajo guardadas en JSON.",
    "workflow": "Elige feature, fix, report, bigdata, migration o release.",
    "steps": "Pasos separados por comas en el orden deseado.",
    "strict": "Tratar también los avisos como errores.",
    "mode": "build para el mapa o impact para analizar consumidores.",
    "symbol": "Identificador, por ejemplo model:res.partner.",
    "depth": "Saltos en el mapa, de 1 a 6. Por defecto, 2.",
    "from_version": "Serie anterior para migraciones. Requiere --before.",
    "model": "Nombre técnico del modelo.", "addon": "Módulo proveedor. Repetible.",
    "method": "Método que se quiere verificar. Repetible.", "field": "Campo que se quiere verificar. Repetible.",
    "version": "Mostrar la versión instalada de la herramienta.",
    "operation": "read, write, search, aggregate, batch, report, import o export.",
    "full": "Incluir el detalle completo.", "view": "Tipo de vista que se va a diseñar.",
    "skill": "Ruta de la guía devuelta por search.", "reference": "Nombre de la referencia Markdown.",
    "section": "Título de la sección.", "directory": "Carpeta de trabajo local.",
    "name": "Operación disponible en odoo-dev tools.", "arguments": "Objeto JSON entre comillas simples.",
    "id": "Identificador corto en minúsculas.", "query": "Texto que se quiere buscar.",
    "title": "Título breve para el caso.", "commit": "Revisión Git para acotar la búsqueda.",
    "pg_port": "Puerto de PostgreSQL. Por defecto, 5432.", "odoo_service": "Servicio de Odoo en Compose.",
    "question": "Pregunta en español o inglés sobre Odoo.", "host": "Endpoint local de Ollama en loopback.",
    "timeout": "Tiempo límite en segundos para la respuesta local.",
}
HINTS["choose"] = HINTS["workflow"]


@lru_cache(maxsize=1)
def installed_version():
    try:
        return version("odoo-dev-toolkit")
    except PackageNotFoundError:
        return "desarrollo"


def children(parser):
    return next((a.choices for a in parser._actions if isinstance(a, argparse._SubParsersAction)), {})


def _usage(action):
    label = LABELS.get(action.dest, action.dest.upper())
    if action.nargs in ("+", "*"):
        label += " …"
    return label if action.required else "[" + label + "]"


def help_page(parser, *, plain=False):
    ui = Screen(plain=plain)
    cmd = parser.prog.removeprefix("odoo-dev").strip()
    sub = children(parser)
    ui.banner(cmd or installed_version())
    if not cmd:
        ui.line("odoo-dev COMANDO [opciones]   ·   Ayuda con odoo-dev help COMANDO")
        for number, (section, names) in enumerate(GROUPS.items(), 1):
            ui.heading(f"{number:02d}   {section}")
            for name in names.split():
                ui.pair(name, sub[name].description, 19)
        ui.heading("Accesos rápidos")
        ui.pair("--format", "human · json · compact · toon", 19)
        ui.pair("--dry-run", "Vista previa sin aplicar cambios.", 19)
        ui.pair("--no-input", "Omitir los asistentes interactivos.", 19)
        ui.pair("--version", "Versión de Odoo Dev.", 19)
        ui.pair("--help", "Ver esta lista.", 19)
        ui.line("Consulta odoo-dev docs formatos para automatizar y odoo-dev docs ia para conectar asistentes.")
        return str(ui)

    if parser.description:
        ui.line(parser.description)
    args = [a for a in parser._actions if not isinstance(a, argparse._SubParsersAction)]
    pos = [a for a in args if not a.option_strings]
    syntax = [parser.prog, *(_usage(a) for a in pos)]
    if sub:
        syntax.append("[ACCIÓN]" if cmd == "workspace" else "ACCIÓN")
    syntax.extend(a.option_strings[-1] + " " + LABELS.get(a.dest, a.dest.upper()) for a in args
                  if a.required and a.option_strings)
    ui.heading("Uso")
    ui.line(" ".join(syntax) + " [opciones]", color="1;36")
    if cmd in NOTES:
        ui.line(NOTES[cmd])
    ui.heading("Ejemplos")
    ui.line("odoo-dev " + EXAMPLES.get(cmd, cmd), color="1;36")
    if cmd in ("plan", "analyze", "debug"):
        ui.line("odoo-dev " + EXAMPLES[cmd] + " --format compact", color="1;36")
    if cmd == "install":
        ui.line("odoo-dev install --agent codex --agent claude --dry-run", color="1;36")
    if cmd == "graph":
        ui.line("odoo-dev graph impact model:res.partner ./addons -v 19", color="1;36")
    if sub:
        ui.heading("Acciones")
        for name, child in sub.items():
            ui.pair(name, child.description or "", 16)
    for title, items in (("Argumentos", pos), ("Opciones", [a for a in args if a.option_strings])):
        if items:
            ui.heading(title)
        for a in items:
            label = ", ".join(a.option_strings) or _usage(a)
            if a.option_strings and a.nargs != 0:
                label += " " + LABELS.get(a.dest, a.dest.upper())
            hint = HINTS["help"] if a.dest == "help" else a.help or HINTS.get(a.dest, "")
            if a.choices and a.dest != "name":
                hint += " Valores · " + ", ".join(a.choices) + "."
            ui.pair(label, hint, 27)
    return str(ui)


class ConsoleParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

        self.add_argument("--version", action="version", version="Odoo Dev " + installed_version(),
                          help=HINTS["version"])
        if self.prog != "odoo-dev":
            # Subparsers must preserve a flag passed before the nested command.
            options = self.add_mutually_exclusive_group()
            default = argparse.SUPPRESS if self.prog.count(" ") > 1 else False
            options.add_argument("--json", action="store_true", default=default, help=HINTS["json"])
            options.add_argument("--text", action="store_true", default=default, help="Salida para personas.")
            options.add_argument("--format", choices=FORMATS, default=default,
                                 help="compact resume decisiones en JSON. toon usa los mismos datos.")
            self.add_argument("--no-input", action="store_true", default=default,
                              help="Sin asistentes interactivos. No autoriza acciones.")
            self.add_argument("--dry-run", action="store_true", default=default,
                              help="Vista previa sin aplicar cambios, usar Docker ni consultar Context7.")

    def format_help(self):
        return help_page(self)

    def error(self, message):
        # argparse usually repeats the complete value. Never echo a user's payload.
        raise UsageError(message)


class UsageError(Exception):
    """An invalid invocation, handled once at the command boundary."""


def _explain(root, argv, exc):
    page = root
    suggestion = ""
    for word in argv[1:] if argv[:1] == ["help"] else argv:
        commands = children(page)
        if not commands or word.startswith("-"):
            break
        if word not in commands:
            match = difflib.get_close_matches(word, commands, n=1, cutoff=0.6)
            if match:
                suggestion = f"¿Quisiste decir {page.prog} {match[0]}?"
            return page.prog, "Comando desconocido.", suggestion
        page = commands[word]
    raw = str(exc)
    if raw in ("Invalid Compose JSON", "Falta el JSON de Compose en la entrada estándar."):
        return page.prog, "Revisa el servicio, el digest y la plataforma. Usa docker compose config --format json.", ""
    # Only interpolate known flag names, never values from the command line.
    flags = [flag for a in page._actions for flag in a.option_strings]
    missing = [flag for flag in flags if flag.startswith("--") and flag in raw]
    option = next((flag for flag in missing if raw.startswith("argument " + flag)), "")
    if "required" in raw:
        needed = ", ".join(missing) or "un argumento obligatorio"
        message = "Falta " + needed + "."
    elif "invalid int value" in raw:
        message = "Se esperaba un número entero" + (" en " + option if option else "") + "."
    elif "expected one argument" in raw:
        message = "Falta el valor de " + (option or "una opción") + "."
    elif "invalid choice" in raw:
        message = "Valor desconocido. Comprueba las opciones disponibles."
    elif "not allowed with" in raw:
        message = "Estas opciones son incompatibles. Elige solo una."
    elif page.prog.endswith("audit-compose"):
        message = "Revisa el JSON de Compose, el servicio, la plataforma y el digest de la imagen."
    else:
        message = "Argumentos incorrectos. Escribe las opciones completas."
    return page.prog, message, suggestion


def usage_error(root, argv, exc):
    prog, message, suggestion = _explain(root, argv, exc)
    hint = prog + " --help"
    data = {"ok": False, "error": message, "help": hint}
    if suggestion:
        data["suggestion"] = suggestion
    if argv[0] in ("analyze", "preflight", "gate"):
        data["release_status"] = "blocked"
    flags = argv[:argv.index("--")] if "--" in argv else argv
    fmt = next((v.split("=", 1)[1] for v in flags if v.startswith("--format=")), "")
    if "--format" in flags and flags.index("--format") + 1 < len(flags):
        fmt = flags[flags.index("--format") + 1]
    if fmt == "json" or "--json" in flags and fmt not in ("compact", "toon"):
        print(serialize(data, "json"))
    elif fmt in ("compact", "toon"):
        command = argv[0] if argv[0] in children(root) else "unknown"
        print(serialize(decision(command, data, failed=True), fmt))
    else:
        ui = Screen(sys.stderr)
        ui.heading("Revisa el comando")
        ui.line(message)
        if suggestion:
            ui.line(suggestion)
        ui.line(hint, color="1;36")
        print(ui, file=sys.stderr, end="")
    raise SystemExit(2) from None


def menu(root, *, interactive=True):
    """Display help only. A menu choice can never invoke the selected operation."""
    ui = Screen()
    ui.banner("Explorar comandos")
    ui.line("Selecciona un área para leer ejemplos. No se ejecutan acciones.")
    for i, title in enumerate(GROUPS, 1):
        ui.pair(str(i), title, 7)
    ui.pair("M", "Manual por capítulos", 7)
    ui.pair("0", "Salir", 7)
    if not (interactive and sys.stdin.isatty() and sys.stdout.isatty()):
        print(ui, end="")
        return
    from .manual import lookup, render
    try:
        while True:
            areas = [(str(i), title) for i, title in enumerate(GROUPS, 1)]
            areas.extend([("m", "Manual por capítulos"), ("0", "Salir")])
            answer = select_option("Explorar ayuda · Solo lectura", areas, "  Área › ")
            if answer in ("0", "q", "salir", ""):
                return
            if answer == "m":
                print(render(lookup([])))
                topic = input("  Capítulo o tema [Enter para volver] › ").strip()
                if topic:
                    try:
                        print(render(lookup([topic])))
                    except ValueError as exc:
                        print(exc)
            elif answer in {str(i) for i in range(1, len(GROUPS)+1)}:
                title = list(GROUPS)[int(answer)-1]
                names = GROUPS[title].split()
                choices = [(str(i), name.ljust(17) + children(root)[name].description)
                           for i, name in enumerate(names, 1)]
                choice = select_option(title, choices, "  Comando o número [Enter para volver] › ")
                name = dict(enumerate(names, 1)).get(int(choice), "") if choice.isdecimal() and len(choice)<3 else choice
                if name in names:
                    children(root)[name].print_help()
                elif not name:
                    continue
                else:
                    print("  Elige un comando de la lista.")
                    continue
            else:
                print("  Elige un número de la lista o M para el manual.")
                continue
            input("  Enter para volver al menú › ")
    except (KeyboardInterrupt, EOFError):
        print()
