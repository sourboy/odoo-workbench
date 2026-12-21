"""Interactive entry point and explicit actions for the local workspace."""
from pathlib import Path
import sys

from . import hub, workspace
from .console import ask
from .sources import list_sources


def add_options(parser):
    commands = parser.add_subparsers(dest="operation")

    def sub(name, description):
        cmd = commands.add_parser(name, help=description, description=description)
        return cmd

    sub("guide", "Leer el manual paso a paso.")
    hub_cmd = sub("hub", "Organizar un Hub multi-proyecto (core, enterprise, catalog, knowledge, projects).")
    hub_cmd.add_argument("hub_action", nargs="?", choices=("status", "init"), default="status",
                         help="status (por defecto) o init para crear y activar el Hub.")
    hub_cmd.add_argument("directory", nargs="?", default="",
                         help=f"Ruta del Hub (por defecto {hub.DEFAULT_HUB} en init, o el Hub activo en status).")
    hub_cmd.add_argument("--preview", action="store_true", help="Mostrar el plan del Hub sin escribir.")
    init = sub("init", "Preparar un proyecto nuevo (directo con '.' o dentro de --home / Hub) sin tocar PostgreSQL externo.")
    init.add_argument("name", nargs="?", default="",
                      help="Nombre técnico (ej. tienda_norte) o '.' para inicializar en la carpeta actual.")
    init.add_argument("-v", "--odoo-version", required=True)
    init.add_argument("--here", action="store_true",
                      help="Inicializar directamente en la carpeta actual vacía (equivale a pasar '.').")
    init.add_argument("--name", dest="project_name", default="",
                      help="Nombre técnico explícito cuando usas '.' o --here.")
    init.add_argument("--docker", action="store_true",
                      help="Generar entorno local endurecido con Docker Compose (no requiere fuentes locales).")
    init.add_argument("--hub", default="",
                      help="Usar un Hub específico (crea en <HUB>/projects/ y habilita su catálogo).")
    init.add_argument("--no-hub", action="store_true",
                      help="Crear un proyecto suelto ignorando el Hub activo.")
    init.add_argument("--with-enterprise", action="store_true",
                      help="Reutilizar enterprise/<serie> del Hub en solo lectura.")
    init.add_argument("--with-shared", action="store_true",
                      help="Reutilizar catalog/shared-addons/<serie> del Hub en solo lectura.")
    init.add_argument("--use-oca", action="append", default=[],
                      help="Reutilizar catalog/oca/<serie>/<REPO> del Hub en solo lectura. Repetible.")
    init.add_argument("--source", default="", help="Fuente completa alternativa para esta serie.")
    init.add_argument("--preview", action="store_true", help="Mostrar el plan sin escribir.")
    init.add_argument("--port", type=int, help="Puerto HTTP local.")
    init.add_argument("--pg-host", default="127.0.0.1", help="127.0.0.1 o directorio del socket Unix local.")
    init.add_argument("--pg-port", type=int, default=5432)
    edition = init.add_mutually_exclusive_group()
    edition.add_argument("--enterprise", default="", help="Directorio que contiene web_enterprise.")
    edition.add_argument("--community-only", action="store_true", help="Rechazar fuentes con web_enterprise.")
    init.add_argument("--oca", action="append", default=[], help="Ruta de un repositorio OCA. Repetible.")
    init.add_argument("--home", default=None, help=f"Carpeta común de proyectos (por defecto <HUB>/projects o {workspace.HOME}).")
    list_cmd = sub("list", "Ver nombre, serie, puerto y base por proyecto.")
    list_cmd.add_argument("--home", default=None, help=f"Carpeta común de proyectos (por defecto <HUB>/projects o {workspace.HOME}).")
    list_cmd.add_argument("--no-hub", action="store_true", help=f"Listar {workspace.HOME} ignorando el Hub activo.")
    for op, text in (("check", "Comprobar las rutas y el perfil sin cambios."),
                     ("refresh", "Actualizar addons_path tras añadir o retirar repositorios.")):
        sub(op, text).add_argument("directory", nargs="?", default=".")


def _parse_wizard_location(choice, default_home):
    raw = choice.strip()
    if raw == ".":
        return {"in_place": True, "home": default_home, "hub_to_init": ""}
    if raw.lower() == "hub":
        target = hub.DEFAULT_HUB
        return {"in_place": False, "home": str(Path(target).expanduser() / "projects"), "hub_to_init": target}
    if raw.lower().startswith("hub:") and raw[4:].strip():
        target = raw[4:].strip()
        return {"in_place": False, "home": str(Path(target).expanduser() / "projects"), "hub_to_init": target}
    return {"in_place": False, "home": raw or default_home, "hub_to_init": ""}


def _sync_hub_doc_for_project(project_root, hub_override="", *, disabled=False):
    if disabled:
        return
    current = hub.active_hub(hub_override)
    if current and Path(project_root).resolve().is_relative_to(current):
        projects = workspace.inventory(current / "projects")["projects"]
        hub.write_hub_environment_doc(current, projects=projects)


def wizard(sources):
    current_hub = hub.active_hub()
    default_home = str(current_hub / "projects") if current_hub else workspace.HOME
    prompt_hint = f"Ubicación [Enter para {default_home}, '.' para mono-ambiente aquí, o 'hub' para Ambiente Completo] › "
    choices = [v for v in sources["sources"] if v in workspace.SUPPORTED]
    if not choices:
        print("No hay fuentes locales registradas todavía.")
        print("Opción rápida multi-OS: crear un entorno local endurecido con Docker Compose (Odoo 17, 18 o 19).")
        if ask("¿Crear proyecto local con Docker Compose? [S/n] ").lower() in ("n", "no"):
            return "Para modo fuentes locales, registra Odoo 17, 18 o 19 con odoo-dev sources RUTA --register."
        version = ask("¿Qué versión de Odoo quieres usar? [17, 18 o 19; Enter para 18] › ") or "18"
        name = ask("Nombre corto del proyecto [por ejemplo tienda_norte] › ")
        loc = _parse_wizard_location(ask(prompt_hint) or default_home, default_home)
        result = workspace.plan(name, version, home=loc["home"],
                                docker=True, in_place=loc["in_place"],
                                target_dir="." if loc["in_place"] else None)
        print(workspace.summary(result))
        if ask("¿Crear estas carpetas, secretos locales y compose.yaml? [s/N] ").lower() not in ("s", "si", "sí"):
            return "Vista previa terminada. No se creó el proyecto."
        if loc["hub_to_init"]:
            hub.init_hub(loc["hub_to_init"])
        created = workspace.create(result)
        _sync_hub_doc_for_project(created["root"])
        return workspace.summary(created)
    print("Vamos a crear un proyecto local. No se instalarán paquetes ni se modificará PostgreSQL.")
    print("Series disponibles · " + ", ".join(choices))
    version = ask("¿Qué versión usa tu cliente? [por ejemplo 18] › ")
    name = ask("Nombre corto del proyecto [por ejemplo tienda_norte] › ")
    loc = _parse_wizard_location(ask(prompt_hint) or default_home, default_home)
    basic = workspace.plan(name, version, home=loc["home"],
                           in_place=loc["in_place"], target_dir="." if loc["in_place"] else None)
    enterprise = ""
    if basic["edition"] == "enterprise-integrado":
        print("Tu fuente ya incluye Enterprise. Para trabajar solo con Community usa otra fuente con --source.")
    else:
        enterprise = ask("Carpeta que contiene web_enterprise [Enter para Community] › ")
    repos = []
    while True:
        repo = ask("Ruta de un repositorio OCA de esta misma serie [Enter para terminar] › ")
        if not repo:
            break
        repos.append(repo)
    pg_port = int(ask("Puerto de tu PostgreSQL local [5432] › ") or "5432")
    result = workspace.plan(name, version, home=loc["home"],
                            enterprise=enterprise, oca=repos, pg_port=pg_port,
                            in_place=loc["in_place"], target_dir="." if loc["in_place"] else None)
    print(workspace.summary(result))
    if ask("¿Crear estas carpetas y archivos? [s/N] ").lower() not in ("s", "si", "sí"):
        return "Vista previa terminada. No se creó el proyecto."
    if loc["hub_to_init"]:
        hub.init_hub(loc["hub_to_init"])
    created = workspace.create(result)
    _sync_hub_doc_for_project(created["root"])
    return workspace.summary(created)


def execute_workspace(args):
    if not args.operation:
        sources = list_sources()
        if args.no_input or not sys.stdin.isatty():
            return {"sources": sources["sources"], "series": workspace.SUPPORTED,
                    "hub": str(current) if (current := hub.active_hub()) else None,
                    "guide": "odoo-dev workspace guide",
                    "example": "odoo-dev workspace init . -v 18 --docker --preview",
                    "example_hub": "odoo-dev workspace hub init ~/Odoo --preview",
                    "example_named": "odoo-dev workspace init tienda -v 18 --docker --preview",
                    "example_local": "odoo-dev workspace init tienda -v 18 --preview"}
        return wizard(sources)
    if args.operation == "guide":
        from .api import read_skill_reference
        manual = read_skill_reference("devops/odoo_workspace", "primer-proyecto.md")
        return manual.partition("\n\n")[2] if manual.startswith("> Evidence:") else manual
    if args.operation == "hub":
        if args.hub_action == "init":
            target = args.directory or hub.DEFAULT_HUB
            preview = args.preview or args.dry_run
            existing_projects = ()
            proj_dir = Path(target).expanduser() / "projects"
            if proj_dir.is_dir() and not proj_dir.is_symlink():
                existing_projects = workspace.inventory(proj_dir)["projects"]
            result = hub.init_hub(target, preview=preview, projects=existing_projects)
            result["projects"] = list(existing_projects)
        else:
            result = hub.hub_status(args.directory)
            if result["configured"] and result.get("projects_dir"):
                result["projects"] = workspace.inventory(result["projects_dir"])["projects"]
    elif args.operation == "list":
        if args.home is not None:
            target_home = args.home
        elif args.no_hub:
            target_home = workspace.HOME
        else:
            current_hub = hub.active_hub()
            target_home = str(current_hub / "projects") if current_hub else workspace.HOME
        result = workspace.inventory(target_home)
    elif args.operation == "init":
        if args.hub and args.no_hub:
            raise ValueError("No combines --hub con --no-hub.")
        uses_hub_catalog = bool(args.with_enterprise or args.with_shared or args.use_oca)
        if uses_hub_catalog and args.no_hub:
            raise ValueError("Las opciones --with-enterprise, --with-shared y --use-oca requieren un Hub activo o --hub RUTA.")
        if args.with_enterprise and (args.enterprise or args.community_only):
            raise ValueError("No combines --with-enterprise con --enterprise ni --community-only.")
        effective_enterprise = args.enterprise
        effective_shared = ""
        effective_oca = list(args.oca)
        if uses_hub_catalog:
            hub_res = hub.resolve_hub_resources(
                args.hub, args.odoo_version,
                with_enterprise=args.with_enterprise,
                with_shared=args.with_shared,
                use_oca=args.use_oca,
            )
            effective_enterprise = hub_res["enterprise"] or effective_enterprise
            effective_shared = hub_res["shared"]
            effective_oca = [*hub_res["oca"], *effective_oca]
        in_place = args.here or args.name == "."
        if in_place:
            if args.home is not None:
                raise ValueError("No combines '.' o --here con --home. Usa uno u otro.")
            if args.name not in ("", ".") and args.project_name:
                raise ValueError("Indica el nombre técnico una sola vez (posicional o con --name).")
            project_name = args.project_name or ("" if args.name in ("", ".") else args.name)
            result = workspace.plan(project_name, args.odoo_version, source=args.source,
                                    port=args.port, enterprise=effective_enterprise,
                                    shared=effective_shared, oca=effective_oca,
                                    pg_host=args.pg_host, pg_port=args.pg_port,
                                    community_only=args.community_only, docker=args.docker,
                                    in_place=True, target_dir=".")
        else:
            if not args.name:
                raise ValueError("Indica un nombre técnico (ej. tienda_norte) o usa '.' / --here para esta carpeta.")
            if args.project_name:
                raise ValueError("Usa --name solo junto con '.' o --here.")
            if args.home is not None and args.hub:
                raise ValueError("No combines --home con --hub. Usa uno u otro.")
            if args.home is not None:
                target_home = args.home
            elif args.no_hub:
                target_home = workspace.HOME
            else:
                current_hub = hub.active_hub(args.hub)
                target_home = str(current_hub / "projects") if current_hub else workspace.HOME
            result = workspace.plan(args.name, args.odoo_version, home=target_home,
                                    source=args.source, port=args.port, enterprise=effective_enterprise,
                                    shared=effective_shared, oca=effective_oca,
                                    pg_host=args.pg_host, pg_port=args.pg_port,
                                    community_only=args.community_only, docker=args.docker)
        if not (args.preview or args.dry_run):
            result = workspace.create(result)
            _sync_hub_doc_for_project(result["root"], args.hub, disabled=args.no_hub)
    else:
        result = workspace.check(args.directory, refresh=args.operation == "refresh", dry_run=args.dry_run)
    return result if args.json else workspace.summary(result)
