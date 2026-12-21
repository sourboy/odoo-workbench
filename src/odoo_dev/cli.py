"""Command line interface for people, terminal agents and CI."""
from importlib.util import find_spec
import inspect
import json
import math
from pathlib import Path
import sys

from . import api
from .agent_output import RELEASE, compact_plan, decision, serialize
from .skill_install import BUNDLED, sync_skills
from .project_profile import apply_profile, initialize
from .cli_help import ConsoleParser, UsageError, children, help_page, installed_version, menu, usage_error
from .cli_views import SUMMARIES, VIEWS as TEXT_VIEWS, present, summary_text
from .inventory import inspect_project
from .project import review_project
from .scaffold import addon_files
from .validate import validate_catalog


def call(name, raw):
    """Only invoke registered operations with their declared primitive types."""
    fn = api.OPERATIONS[name]
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Arguments must be a JSON object.")
    sig = inspect.signature(fn, eval_str=True)
    bound = sig.bind(**data)
    for key, value in bound.arguments.items():
        expected = sig.parameters[key].annotation
        if type(value) is not expected and not (expected is float and type(value) is int):
            raise ValueError(f"Invalid {key}, expected {expected.__name__}.")
        if type(value) is float and not math.isfinite(value):
            raise ValueError("Numbers must be finite.")
    return fn(**data)


def parser():
    root = ConsoleParser(prog="odoo-dev")
    subs = root.add_subparsers(dest="action", required=True)
    def command(name, help_text, *, version=None, aliases=()):
        cmd = subs.add_parser(name, help=help_text, description=help_text, aliases=list(aliases))
        cmd.set_defaults(action=name)
        project = (version is not None or name == "workflow") and name not in ("gate", "sources", "guard")
        if project:
            cmd.set_defaults(uses_project=True, needs_series=bool(version))
            cmd.add_argument("--no-project", action="store_true", help="Ignorar las preferencias de odoo-dev init.")
        if version is not None:
            cmd.add_argument("--odoo-version", "-v", default="", required=version and not project,
                             help="Serie de Odoo. Si la omites se usa el perfil del proyecto." if project else None)
        return cmd

    command("menu", "Explorar la ayuda por área sin ejecutar comandos.")
    command("help", "Ver opciones y ejemplos de un comando.").add_argument(
        "topic", nargs="*", help="Comando y, si corresponde, acción.")
    command("docs", "Leer el manual sin conexión.").add_argument(
        "topic", nargs="*", help="Capítulo, número, palabra clave o todo.")
    command("doctor", "Comprobar la instalación y los adaptadores.")
    command("setup", "Seleccionar fuentes, flujo de desarrollo y entorno local.")
    from .wiki import configure
    configure(command("wiki", "Documentar, revisar o buscar casos privados por versión."))
    from .learning import configure as learning_options
    learning_options(command("learn", "Aprender de notas locales de Obsidian mediante controles por serie."))
    from .workspace_cli import add_options
    add_options(command("workspace", "Preparar proyectos locales y separar versiones de Odoo."))
    command("guard", "Crear el complemento de instalación para Aplicaciones de Odoo 17–19.",
            version=True).add_argument("directory", type=Path, help="Directorio de addons de destino.")
    from .install_cli import configure as configure_install
    configure_install(command("install", "Detectar asistentes e instalar guías opcionales."),
                      command("update", "Revisar o sincronizar las guías de los asistentes instalados."))
    init = command("init", "Guardar serie y flujo en un proyecto existente.")
    init.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    init.add_argument("-v", "--odoo-version", required=True)
    init.add_argument("--workflow", default="auto", help="auto decide según la tarea. También acepta un flujo fijo.")
    init.add_argument("--steps", default="")
    command("instructions", "Mostrar las instrucciones portátiles para agentes.")
    design = command("design", "Diseñar etapas, pruebas y evidencia de un cambio.", version=True)
    design.add_argument("task")
    design.add_argument("--workflow", default="")
    design.add_argument("--steps", default="")
    design.add_argument("--record-count", type=int, default=0)
    design.add_argument("--config", type=Path)
    security = command("security", "Revisar permisos CSV y prácticas defensivas en Python.", version=True)
    security.add_argument("path", type=Path)
    security.add_argument("--strict", action="store_true")
    style_cmd = command("style", "Revisar convenciones OCA de código, traducciones, XML y manifiesto.", version=True)
    style_cmd.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    style_cmd.add_argument("--strict", action="store_true", help="Fallar también ante avisos de estilo OCA.")
    graph = command("graph", "Mapa local de dependencias Odoo y consumidores.", version=True)
    graph.add_argument("mode", choices=("build", "impact"))
    graph.add_argument("symbol", nargs="?")
    graph.add_argument("path", type=Path)
    graph.add_argument("--depth", type=int, default=2)
    graph.add_argument("--graphify", action="store_true", help="Agrupar el grafo con Graphify local.")
    graph.add_argument("--output", type=Path, help="Nuevo JSON privado fuera de Git.")
    command("tools", "Listar operaciones y argumentos disponibles.")
    flow = command("workflow", "Mostrar, elegir o personalizar el flujo de trabajo.")
    flow.add_argument("task", nargs="?", default="")
    flow.add_argument("--choose", default="")
    flow.add_argument("--steps", default="", help="Pasos separados por comas, en el orden deseado.")
    flow.add_argument("--record-count", type=int, default=0)
    flow.add_argument("--config", type=Path)
    flow.add_argument("--save", type=Path, help="Crear un archivo de preferencias sin sobrescribir.")
    sources = command("sources", "Localizar fuentes de Odoo o consultar series registradas.", version=False)
    sources.add_argument("folder", nargs="?", default="")
    sources.add_argument("--register", action="store_true", help="Guardar rutas validadas para futuros usos.")
    for name, description in (
        ("verify", "Comprobar usos de un proyecto o consultar un modelo en las fuentes locales."),
        ("risk", "Evaluar riesgos para la base, filestore y volumen."),
        ("preflight", "Revisar fuentes, cambios, riesgos y pruebas pendientes antes de entregar."),
        ("analyze", "Combinar revisión, plan por skills y grafo local. Salidas opcionales y privadas."),
        ("gate", "Bloquear la entrega si faltan controles o evidencias del candidato."),
    ):
        cmd = command(name, description, version=name not in ("preflight", "analyze"))
        cmd.add_argument("path", type=Path, nargs="?", default=None if name == "verify" else Path.cwd())
        cmd.add_argument("--before", type=Path, help="Carpeta con los addons de la revisión anterior.")
        cmd.add_argument("--from-version", default="")
        if name != "risk":
            cmd.add_argument("--source", default="", help="Raíz de la fuente de destino.")
            cmd.add_argument("--from-source", default="", help="Raíz de la fuente de origen.")
        if name == "verify":
            cmd.add_argument("--model", default="")
            for option in ("addon", "method", "field"):
                cmd.add_argument("--" + option, action="append", default=[], help=None)
        else:
            cmd.add_argument("--record-count", type=int, default=0)
        if name == "risk":
            cmd.add_argument("--strict", action="store_true")
        if name in ("verify", "analyze"):
            cmd.add_argument("--context7", action="store_true", help="Consultar documentación pública de la serie por red.")
        if name == "analyze":
            cmd.add_argument("--dashboard", type=Path, help="Crear un HTML privado fuera de Git.")
            cmd.add_argument("--obsidian", type=Path, help="Bóveda privada para una nota anónima.")
            cmd.add_argument("--graphify", action="store_true", help="Agrupar el grafo con Graphify local.")
        if name in ("preflight", "analyze"):
            cmd.add_argument("--base", help="Commit local contra el que comparar. Alternativa a --before.")
        if name in ("preflight", "analyze", "gate"):
            cmd.add_argument("--workflow", default="")
            cmd.add_argument("--config", type=Path)
        if name == "gate":
            cmd.add_argument("--artifact", default="", help="sha256:… del artefacto de entrega.")
            cmd.add_argument("--evidence", type=Path, help="Informe firmado por CI de confianza.")
            cmd.add_argument("--receipt-dir", type=Path, help="Solo en CI, guardar aprobaciones para el complemento.")
    invoke = command("call", "Consultar una operación con argumentos JSON.")
    invoke.add_argument("name", choices=tuple(api.OPERATIONS))
    invoke.add_argument("arguments", nargs="?", default="{}")
    for name, help_text in [("plan", "Planificar un cambio y comparar alternativas."), ("search", "Buscar guías por tarea o síntoma."),
                            ("reuse", "Buscar módulos nativos o de la OCA."), ("debug", "Organizar el diagnóstico de un error.")]:
        cmd = command(name, help_text, version=False)
        cmd.add_argument("task")
        if name == "plan":
            cmd.add_argument("--config", type=Path)
            cmd.add_argument("--workflow", default="")
            cmd.add_argument("--record-count", type=int, default=0)
            cmd.add_argument("--operation", default="read")
            cmd.add_argument("--full", action="store_true")
    from .ux import VIEWS
    ux = command("ux", "Recomendar distribución y widgets nativos según la serie y la tarea.", version=True)
    ux.add_argument("task", nargs="?", default="")
    ux.add_argument("--view", choices=VIEWS + ("tree",), default="")
    ux.add_argument("--widget", default="", help="Nombre técnico del widget a contrastar.")
    ux.add_argument("--field-type", default="", help="Tipo ORM, por ejemplo selection o many2one.")
    source = ux.add_mutually_exclusive_group()
    source.add_argument("--local", action="store_true", help="Comparar con la fuente registrada.")
    source.add_argument("--source", help="Comparar con otra distribución local de la misma serie.")
    read = command("read", "Leer una guía, sección o referencia.", version=False)
    read.add_argument("skill")
    group = read.add_mutually_exclusive_group()
    group.add_argument("--reference")
    group.add_argument("--section")
    for name in ("inspect", "review"):
        cmd = command(name, "Explorar módulos y dependencias del proyecto." if name == "inspect" else
                      "Revisar módulos sin ejecutar su código.", version=True if name == "review" else None)
        cmd.add_argument("path", type=Path, default=Path.cwd(), nargs="?")
        if name == "inspect":
            cmd.add_argument("--full", action="store_true")
        else:
            cmd.add_argument("--strict", action="store_true", help="Fallar también ante avisos.")
    impact = command("impact", "Identificar módulos y reportes afectados.", version=True)
    impact.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    baseline = impact.add_mutually_exclusive_group()
    baseline.add_argument("--base", default="HEAD", help="Revisión local de Git. Por defecto, HEAD.")
    baseline.add_argument("--before", type=Path, help="Carpeta anterior. Alternativa a --base.")
    impact.add_argument("--strict", action="store_true", help="Fallar también ante riesgos o falta de pruebas.")
    impact.add_argument("--run", action="store_true", help="Probar juntos los módulos afectados en Docker local.")
    impact.add_argument("--config", type=Path)
    command("scaffold", "Crear la estructura de un módulo nuevo.", version=True,
            aliases=("scaffold-addon",)).add_argument("path", type=Path)
    command("validate-addon", "Comprobar un módulo individual.", version=True).add_argument("path", type=Path)
    lab = command("test", "Preparar o ejecutar pruebas aisladas en Docker.", version=True)
    lab.add_argument("path", type=Path)
    lab.add_argument("--run", action="store_true", help="Ejecutar el módulo en contenedores temporales.")
    lab.add_argument("--dependency", action="append", type=Path, default=[], help="Módulo local adicional. Repetible.")
    lab.add_argument("--config", type=Path)
    from .deployment import configure
    configure(command("audit-compose", "Revisar la seguridad de Compose desde la entrada estándar."))
    from .probe import configure as configure_probe
    configure_probe(command("probe", "Inspeccionar una instancia Odoo viva en solo lectura (XML-RPC y JSON-2)."))
    from .stack import configure as configure_stack
    configure_stack(command("stack", "Fijar commits de repositorios y generar Dockerfile reproducible del proyecto."))
    from .maintain import configure as configure_maintain
    configure_maintain(command("maintain", "Mantenimiento local: actualización -u selectiva, auditoría i18n y snapshots BD+filestore."))
    from .panel import configure as configure_panel
    configure_panel(command("panel", "Centro visual web en Owl 3 (solo lectura): ambiente, DevOps, grafo, seguridad y tests."))
    ask_cmd = command("ask", "Consultar sugerencias locales con Ollama usando evidencia de Odoo Dev.", version=False)
    ask_cmd.add_argument("question", help="Pregunta concreta sobre desarrollo o diagnóstico Odoo.")
    ask_cmd.add_argument("--model", default="", help="Modelo local de Ollama (por defecto qwen2.5-coder:3b).")
    ask_cmd.add_argument("--host", default="", help="URL local de Ollama en loopback (por defecto http://127.0.0.1:11434).")
    ask_cmd.add_argument("--timeout", type=int, default=45, help="Tiempo máximo en segundos (5–180).")
    return root


def execute(args):
    action = args.action
    version = getattr(args, "odoo_version", "")
    if action == "docs":
        from .manual import lookup, render
        manual = lookup(args.topic)
        return manual if args.json else render(manual)
    if action == "setup":
        from .onboarding import setup
        return setup(not args.no_input)
    if action == "wiki":
        from .wiki import execute as execute_wiki
        return execute_wiki(args)
    if action == "learn":
        from .learning import execute as learn
        return learn(args)
    if action == "workspace":
        from .workspace_cli import execute_workspace
        return execute_workspace(args)
    if action == "panel":
        from .panel import execute as execute_panel
        return execute_panel(args)
    if action == "guard":
        from .guard import export_guard
        return export_guard(args.directory, version, dry_run=args.dry_run)
    if action == "workflow":
        from .workflows import workflow
        result = workflow(args.task, args.choose, args.steps, args.record_count, args.config)
        if args.save:
            from .onboarding import save_workflow
            save_workflow(args.save, result)
        return result
    if action == "sources":
        from .sources import list_sources
        return list_sources(args.folder, version, register=args.register)
    if action == "verify":
        from .native import verify
        result = verify(version, source=args.source, project=args.path, model=args.model, methods=args.method,
                      fields=args.field, addons=args.addon, previous_version=args.from_version,
                      previous_source=args.from_source, before=args.before)
        if args.context7:
            from .context_docs import documentation
            result["documentation"] = documentation(version, result["checked"], online=True)
        return result
    if action == "risk":
        from .risk import assess_risk
        return assess_risk(args.path, version, count=args.record_count, before=args.before,
                           previous_version=args.from_version, strict=args.strict)
    if action in ("preflight", "analyze"):
        from .preflight import preflight, preflight_git
        options = dict(source=args.source, previous_version=args.from_version, previous_source=args.from_source,
                       choice=args.workflow, config=args.config, count=args.record_count)
        if args.base:
            if args.before:
                raise ValueError("Elige --base o --before.")
            result = preflight_git(args.path, version, args.base, **options)
        else:
            result = preflight(args.path, version, before=args.before, **options)
        if action == "analyze":
            from .improvements import analyze
            return analyze(result, graphify=args.graphify, dashboard=args.dashboard,
                           vault=args.obsidian, online=args.context7)
        return result
    if action == "gate":
        from .gate import delivery_gate
        return delivery_gate(args.path, version, source=args.source, before=args.before, count=args.record_count,
                             previous_version=args.from_version, previous_source=args.from_source,
                             choice=args.workflow, config=args.config, artifact=args.artifact, evidence=args.evidence,
                             receipt_dir=args.receipt_dir)
    if action == "doctor":
        result = validate_catalog()
        return {**result, "ok": not result["errors"], "python": sys.version.split()[0],
                "adapters_installed": {name: find_spec(name) is not None for name in ("mcp", "docker")},
                "version": installed_version(), "operations": len(api.OPERATIONS), "catalog_roots": [str(path) for path in api.SKILL_ROOTS]}
    if action == "install":
        from .install_cli import install_guides
        return install_guides(args)
    if action == "init":
        return initialize(args.path, version, args.workflow, args.steps, dry_run=args.dry_run)
    if action == "update":
        return sync_skills(args.agent, local=args.local, apply=args.apply and not args.dry_run, existing_only=True)
    if action == "audit-compose":
        from .deployment import read_report
        try:
            return read_report(args)
        except (ValueError, TypeError, AttributeError, RecursionError) as exc:
            raise UsageError("Invalid Compose JSON") from exc
    if action == "probe":
        from .probe import execute as execute_probe
        return execute_probe(args)
    if action == "stack":
        from .stack import execute as execute_stack
        return execute_stack(args)
    if action == "maintain":
        from .maintain import execute as execute_maintain
        return execute_maintain(args)
    if action == "ask":
        from .local_ai import ask_ollama
        return ask_ollama(args.question, version=version, model=args.model,
                          host=args.host, timeout=args.timeout, dry_run=args.dry_run)
    if action == "instructions":
        return BUNDLED.read_text(encoding="utf-8")
    if action == "tools":
        return {name: str(inspect.signature(fn)) for name, fn in api.OPERATIONS.items()}
    if action == "call":
        return call(args.name, args.arguments)
    if action == "ux":
        from .guidance import version_profile
        from .ux import experience_plan
        result = experience_plan(args.task, "read", version_profile(version), view=args.view,
                                 widget=args.widget, field_type=args.field_type.lower(),
                                 source="" if args.local else args.source)
        result["ok"] = result["status"] == "guidance"
        return result
    if action == "design":
        from .engineering import engineering_plan
        from .workflows import workflow
        from .sources import series
        flow = workflow(args.task, args.workflow, args.steps, args.record_count, args.config)
        return engineering_plan(args.task, series(version), flow, args.record_count)
    if action == "security":
        from .security_review import security_review
        result = security_review(args.path, version)
        if args.strict and result["warnings"]:
            result["ok"] = False
        return result
    if action == "style":
        from .style import style_review
        result = style_review(args.path, version)
        if args.strict and result["warnings"]:
            result["ok"] = False
        return result
    if action == "graph":
        from .odoo_graph import build_graph, summarize, export_private
        if (args.mode == "impact") != bool(args.symbol):
            raise ValueError("Usa graph build RUTA o graph impact SÍMBOLO RUTA.")
        graph = build_graph(args.path, version, args.graphify)
        result = summarize(graph, args.symbol, args.depth)
        if args.output:
            export_private(graph, args.output, args.path)
            result["exported"] = True
        return result
    if action == "plan":
        plan = json.loads(api.get_development_blueprint(args.task, version, args.record_count, args.operation))
        if (args.config or args.workflow) and "error" not in plan:
            from .workflows import workflow
            from .deliberation import deliberation
            plan["workflow"] = workflow(args.task, args.workflow, count=args.record_count, config=args.config)
            plan["challenge"] = deliberation(args.task, plan["workflow"]["workflow"],
                                             plan["workload"]["operation"], args.record_count)
        if args.full and "error" not in plan:
            from .engineering import engineering_plan
            plan["engineering"] = engineering_plan(args.task, version, plan["workflow"], args.record_count)
        if args.full or "error" in plan:
            return plan
        return compact_plan(plan)
    if action == "search":
        return api.find_skill_for_task(args.task, version)
    if action == "debug":
        return api.get_debugging_plan(args.task, version)
    if action == "reuse":
        return api.find_existing_addons(args.task, version)
    if action == "read":
        if args.reference:
            return api.read_skill_reference(args.skill, args.reference, version)
        if args.section:
            return api.get_skill_section(args.skill, args.section, version)
        return api.read_skill(args.skill, version)
    if action == "inspect":
        return inspect_project(args.path, full=args.full)
    if action == "impact":
        if args.before is not None:
            from .impact import analyze_changes
            return analyze_changes(args.path, args.before, version, strict=args.strict, run=args.run)
        from .git_base import compare_git
        return compare_git(args.path, args.base, version, strict=args.strict, run=args.run)
    if action == "review":
        result = review_project(args.path, version)
        if args.strict and result["warnings"]:
            result["ok"] = False
        return result
    if action == "validate-addon":
        return api.validate_addon(str(args.path), version)
    if action == "scaffold":
        files = addon_files(args.path.name, version)
        if args.dry_run:
            if args.path.exists() or args.path.is_symlink() or not args.path.parent.is_dir():
                raise ValueError("Elige una carpeta nueva dentro de un directorio existente.")
            return {"ok": True, "path": str(args.path), "files": sorted(files)}
        args.path.mkdir()
        for name, content in files.items():
            file = args.path / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("x", encoding="utf-8") as out:
                out.write(content)
        return str(args.path)
    if action == "test":
        from .lab import test_addon
        return test_addon(args.path, version, args.dependency, run=args.run)
    raise ValueError("Unsupported command")


def main(argv=None):
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        from .console import welcome
        print(welcome(installed_version(), len(dict(api._all_skills())), len(api.OPERATIONS)), end="")
        return
    root = parser()
    try:
        return _run(root, list(argv))
    except UsageError as exc:
        usage_error(root, list(argv), exc)


def _run(root, argv):
    args = root.parse_args(argv)
    if sum(bool(flag) for flag in (args.json, args.text, args.format)) > 1:
        root.error("Elige un solo formato.")
    if args.format:
        args.json = args.format != "human"
        args.text = args.format == "human"
    args.no_input = args.no_input or args.json or args.dry_run
    if args.action == "menu" and not args.json:
        return menu(root, interactive=not args.no_input)
    if args.action in ("help", "menu"):
        page = root
        for name in getattr(args, "topic", []):
            if name not in children(page):
                page.error("Comando de ayuda desconocido.")
            page = children(page)[name]
        text = help_page(page, plain=args.json)
        print(serialize({"help": text}, args.format) if args.json else text.rstrip())
        return
    if args.action == "audit-compose" and sys.stdin.isatty() and args.no_input:
        root.error("Falta el JSON de Compose en la entrada estándar.")
    skipped = []
    if args.dry_run:
        # Explicit write commands validate their planned files in their own handlers.
        for key in ("run", "register", "save", "context7", "dashboard", "obsidian", "output",
                    "receipt_dir", "graphify"):
            if getattr(args, key, None):
                skipped.append("--" + key.replace("_", "-"))
                setattr(args, key, False if isinstance(getattr(args, key), bool) else None)
    try:
        apply_profile(args)
        if getattr(args, "needs_series", False) and not args.odoo_version:
            root.error("required --odoo-version")
        preference = None
        if args.action in ("test", "impact") and args.run and not args.no_input and sys.stdin.isatty():
            from .onboarding import prepare_lab
            preference = prepare_lab(args.path, args.odoo_version, config=args.config)
        prompts = not args.no_input and (
            args.action in ("setup", "install")
            or (args.action == "workspace" and not args.operation)
            or (args.action == "panel" and getattr(args, "serve", False))
        )
        from .console import progress
        title = children(root)[args.action].description.rstrip(".")
        with progress(title, enabled=not (args.json or prompts) and sys.stdout.isatty()):
            result = execute(args)
        if preference:
            result["workflow"] = {k: preference[k] for k in ("workflow", "steps")}
        if isinstance(result, str):
            if result.startswith("ERROR"):
                result = {"error": result}
            elif result.startswith(("{", "[")) and args.action != "scaffold":
                try:
                    result = json.loads(result)
                except ValueError:
                    pass
    except (ValueError, OSError, TypeError, RecursionError, SyntaxError) as exc:
        result = {"error": str(exc)}
        if args.action in RELEASE:
            result.update(ok=False, release_status="blocked")
    if args.dry_run and isinstance(result, dict):
        result["dry_run"] = True
        if skipped:
            result["skipped"] = skipped
        if args.action == "gate":
            result.update(ok=False, release_status="blocked")
            if "error" not in result:
                result["errors"].append("Una vista previa no autoriza la entrega.")
    failed = isinstance(result, dict) and ("error" in result or result.get("ok") is False)
    _output(args, result, failed)
    if failed:
        raise SystemExit(1)


def _output(args, result, failed):
    if args.format in ("compact", "toon"):
        data = decision(args.action, result, failed=failed, version=getattr(args, "odoo_version", ""),
                        dry_run=args.dry_run)
        print(serialize(data, args.format))
        return
    if args.json:
        print(serialize(result, "json"))
        return
    human = args.text or sys.stdout.isatty()
    if isinstance(result, dict) and "error" in result:
        print(present(args.action, result, stream=sys.stderr), file=sys.stderr, end="")
        return
    if human and args.dry_run:
        print("  ◇  Vista previa · Sin cambios")
        if isinstance(result, dict) and result.get("skipped"):
            print("     Opciones omitidas · " + ", ".join(result["skipped"]))
    if human and args.action in TEXT_VIEWS:
        print(present(args.action, result), end="")
    elif args.action in SUMMARIES and "error" not in result:
        print(summary_text(args.action, result, human))
    elif human and isinstance(result, dict):
        from .cli_views import details
        print(details(args.action, result), end="")
    elif not isinstance(result, str):
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result)
