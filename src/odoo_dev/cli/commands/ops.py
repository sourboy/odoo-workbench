"""Operations Typer sub-apps and commands: workspace, stack, maintain, probe, panel, audit-compose."""
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

import typer

from ... import bundle, hub, workspace
from ...bundle import execute as execute_bundle
from ...cli_help import UsageError
from ...deployment import read_report as read_compose_report
from ...maintain import execute as execute_maintain
from ...panel import execute as execute_panel
from ...probe import execute as execute_probe
from ...stack import execute as execute_stack
from ...workspace_cli import execute_workspace
from ..runtime import OdooTyper, get_state, run_action


def _build_workspace_app() -> OdooTyper:
    subapp = OdooTyper(
        help="Preparar proyectos locales y separar versiones de Odoo.",
        invoke_without_command=True,
    )

    @subapp.callback()
    def cmd_default(ctx: typer.Context) -> None:
        if ctx.invoked_subcommand is None:
            state = get_state(ctx)
            run_action(ctx, "workspace", SimpleNamespace(operation=None), execute_workspace, prompts=not state.no_input)

    @subapp.command("guide", help="Leer el manual paso a paso.")
    def cmd_guide(ctx: typer.Context) -> None:
        run_action(ctx, "workspace", SimpleNamespace(operation="guide"), execute_workspace)

    @subapp.command("hub", help="Organizar un Hub multi-proyecto (core, enterprise, catalog, knowledge, projects).")
    def cmd_hub(
        ctx: typer.Context,
        hub_action: Annotated[Literal["status", "init"], typer.Argument(help="status (por defecto) o init para crear y activar el Hub.")] = "status",
        directory: Annotated[str, typer.Argument(help=f"Ruta del Hub (por defecto {hub.DEFAULT_HUB} en init, o el Hub activo en status).")] = "",
        preview: Annotated[bool, typer.Option("--preview", help="Mostrar el plan del Hub sin escribir.")] = False,
    ) -> None:
        ns = SimpleNamespace(operation="hub", hub_action=hub_action, directory=directory, preview=preview)
        run_action(ctx, "workspace", ns, execute_workspace)

    @subapp.command("init", help="Preparar un proyecto nuevo (directo con '.' o dentro de --home / Hub) sin tocar PostgreSQL externo.")
    def cmd_init(
        ctx: typer.Context,
        name: Annotated[str, typer.Argument(help="Nombre técnico (ej. tienda_norte) o '.' para inicializar en la carpeta actual.")] = "",
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = ...,  # type: ignore[assignment]
        here: Annotated[bool, typer.Option("--here", help="Inicializar directamente en la carpeta actual vacía (equivale a pasar '.').")] = False,
        project_name: Annotated[str, typer.Option("--name", help="Nombre técnico explícito cuando usas '.' o --here.")] = "",
        docker: Annotated[bool, typer.Option("--docker", help="Generar entorno local endurecido con Docker Compose (no requiere fuentes locales).")] = False,
        hub_path: Annotated[str, typer.Option("--hub", help="Usar un Hub específico (crea en <HUB>/projects/ y habilita su catálogo).")] = "",
        no_hub: Annotated[bool, typer.Option("--no-hub", help="Crear un proyecto suelto ignorando el Hub activo.")] = False,
        with_enterprise: Annotated[bool, typer.Option("--with-enterprise", help="Reutilizar enterprise/<serie> del Hub en solo lectura.")] = False,
        with_shared: Annotated[bool, typer.Option("--with-shared", help="Reutilizar catalog/shared-addons/<serie> del Hub en solo lectura.")] = False,
        use_oca: Annotated[Optional[list[str]], typer.Option("--use-oca", help="Reutilizar catalog/oca/<serie>/<REPO> del Hub en solo lectura. Repetible.")] = None,
        source: Annotated[str, typer.Option("--source", help="Fuente completa alternativa para esta serie.")] = "",
        preview: Annotated[bool, typer.Option("--preview", help="Mostrar el plan sin escribir.")] = False,
        port: Annotated[Optional[int], typer.Option("--port", help="Puerto HTTP local.")] = None,
        pg_host: Annotated[str, typer.Option("--pg-host", help="127.0.0.1 o directorio del socket Unix local.")] = "127.0.0.1",
        pg_port: Annotated[int, typer.Option("--pg-port")] = 5432,
        enterprise: Annotated[str, typer.Option("--enterprise", help="Directorio que contiene web_enterprise.")] = "",
        community_only: Annotated[bool, typer.Option("--community-only", help="Rechazar fuentes con web_enterprise.")] = False,
        oca: Annotated[Optional[list[str]], typer.Option("--oca", help="Ruta de un repositorio OCA. Repetible.")] = None,
        home: Annotated[Optional[str], typer.Option("--home", help=f"Carpeta común de proyectos (por defecto <HUB>/projects o {workspace.HOME}).")] = None,
    ) -> None:
        if enterprise and community_only:
            raise UsageError("Estas opciones son incompatibles. Elige solo una.")
        ns = SimpleNamespace(
            operation="init", name=name, odoo_version=odoo_version, here=here, project_name=project_name,
            docker=docker, hub=hub_path, no_hub=no_hub, with_enterprise=with_enterprise, with_shared=with_shared,
            use_oca=list(use_oca or []), source=source, preview=preview, port=port, pg_host=pg_host, pg_port=pg_port,
            enterprise=enterprise, community_only=community_only, oca=list(oca or []), home=home,
        )
        run_action(ctx, "workspace", ns, execute_workspace)

    @subapp.command("list", help="Ver nombre, serie, puerto y base por proyecto.")
    def cmd_list(
        ctx: typer.Context,
        home: Annotated[Optional[str], typer.Option("--home", help=f"Carpeta común de proyectos (por defecto <HUB>/projects o {workspace.HOME}).")] = None,
        no_hub: Annotated[bool, typer.Option("--no-hub", help=f"Listar {workspace.HOME} ignorando el Hub activo.")] = False,
    ) -> None:
        run_action(ctx, "workspace", SimpleNamespace(operation="list", home=home, no_hub=no_hub), execute_workspace)

    @subapp.command("check", help="Comprobar las rutas y el perfil sin cambios.")
    def cmd_check(ctx: typer.Context, directory: Annotated[str, typer.Argument()] = ".") -> None:
        run_action(ctx, "workspace", SimpleNamespace(operation="check", directory=directory), execute_workspace)

    @subapp.command("refresh", help="Actualizar addons_path tras añadir o retirar repositorios.")
    def cmd_refresh(ctx: typer.Context, directory: Annotated[str, typer.Argument()] = ".") -> None:
        run_action(ctx, "workspace", SimpleNamespace(operation="refresh", directory=directory), execute_workspace)

    return subapp


def _ask_line(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    sys.stderr.write(f"{prompt}{suffix}: ")
    sys.stderr.flush()
    raw = sys.stdin.readline()
    if raw == "":
        return default
    ans = raw.strip()
    return ans if ans else default


def _ask_yes_no(prompt: str, default: bool) -> bool:
    hint = "S/n" if default else "s/N"
    ans = _ask_line(f"{prompt} ({hint})", "s" if default else "n").strip().lower()
    if ans in ("s", "si", "sí", "y", "yes", "1"):
        return True
    if ans in ("n", "no", "0"):
        return False
    return default


def _run_export_wizard(root: Path, ns: SimpleNamespace) -> None:
    saved = bundle.load_deploy_config(root) if root.is_dir() else {}
    detected = ns.odoo_version or bundle.detect_series(root)
    if detected:
        ns.odoo_version = detected
        sys.stderr.write(f"Exportación interactiva · {root.name} · Odoo {detected} (detectado)\n")
    else:
        ns.odoo_version = _ask_line("Versión de Odoo (17 / 18 / 19)", "19")

    def_profile = ns.profile or str(saved.get("profile", "docker"))
    prof = _ask_line("Perfil de despliegue (docker / cloud / bigdata)", def_profile).strip().lower()
    if prof not in bundle.PROFILES:
        raise ValueError(f"Perfil inválido: {prof!r}. Usa docker, cloud o bigdata.")
    ns.profile = prof

    defaults_map = {"docker": ("4", "8", "0"), "cloud": ("4", "8", "8"), "bigdata": ("8", "16", "16")}
    def_cpu, def_ram, def_pg_ram = defaults_map[prof]
    if saved.get("cpus"):
        def_cpu = f"{float(saved['cpus']):g}"
    if saved.get("ram_gb"):
        def_ram = f"{float(saved['ram_gb']):g}"
    if saved.get("pg_ram_gb"):
        def_pg_ram = f"{float(saved['pg_ram_gb']):g}"

    ns.cpus = float(_ask_line("vCPU del servidor/nodo", def_cpu))
    ns.ram_gb = float(_ask_line("RAM del servidor/nodo (GiB)", def_ram))
    if prof in ("cloud", "bigdata"):
        ns.pg_ram_gb = float(_ask_line("RAM de PostgreSQL dedicado (GiB)", def_pg_ram))

    major = bundle.major_version(ns.odoo_version)
    slug_default = bundle._derive_slug(root, ns.name)
    def_db = ns.db_name or str(saved.get("db_name") or f"{slug_default}_{major}_prod")
    ns.db_name = _ask_line("Nombre de base de datos (ODOO_DB_NAME)", def_db)

    if prof in ("cloud", "bigdata") and not ns.local_db:
        def_host = ns.db_host or str(saved.get("db_host") or "postgres.internal")
        ns.db_host = _ask_line("Host privado de PostgreSQL (ODOO_DB_HOST)", def_host)

    def_port = str(ns.http_port or saved.get("http_port") or 8069)
    ns.http_port = int(_ask_line("Puerto HTTP local detrás del proxy TLS (ODOO_HTTP_PORT)", def_port))

    ns.with_ci = _ask_yes_no("¿Incluir plantillas CI/CD con Trivy?", bool(ns.with_ci if ns.with_ci is not None else saved.get("with_ci", False)))
    ns.with_k8s = _ask_yes_no("¿Incluir manifiestos Kubernetes endurecidos?", bool(ns.with_k8s if ns.with_k8s is not None else saved.get("with_k8s", False)))
    ns.save_config = _ask_yes_no("¿Guardar estas preferencias (sin secretos) en .odoo-dev-deploy.json para futuros redeploys?", True)


def _build_stack_app() -> OdooTyper:
    subapp = OdooTyper(
        help="Fijar commits de repositorios y generar Dockerfile reproducible del proyecto.",
        invoke_without_command=True,
    )

    @subapp.callback()
    def cmd_default(ctx: typer.Context) -> None:
        if ctx.invoked_subcommand is None:
            run_action(ctx, "stack", SimpleNamespace(stack_action=None, path=Path.cwd(), strict=False), execute_stack)

    @subapp.command("init", help="Crear odoo-stack.json con los repositorios del proyecto.")
    def cmd_init(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = ...,  # type: ignore[assignment]
        base_image: Annotated[str, typer.Option("--base-image", help="Imagen Docker base (ej. odoo:19.0 o con @sha256:...).")] = "",
        force: Annotated[bool, typer.Option("--force", help="Regenerar odoo-stack.json si ya existe.")] = False,
    ) -> None:
        ns = SimpleNamespace(stack_action="init", path=path or Path.cwd(), odoo_version=odoo_version, base_image=base_image, force=force)
        run_action(ctx, "stack", ns, execute_stack)

    @subapp.command("lock", help="Fijar commits SHA y huellas de manifiestos en odoo-stack.lock.json.")
    def cmd_lock(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        allow_dirty: Annotated[bool, typer.Option("--allow-dirty", help="Permitir fijar aunque haya cambios sin commit.")] = False,
    ) -> None:
        ns = SimpleNamespace(stack_action="lock", path=path or Path.cwd(), allow_dirty=allow_dirty)
        run_action(ctx, "stack", ns, execute_stack)

    @subapp.command("check", help="Verificar deriva de commits, ramas y manifiestos frente al lockfile.")
    def cmd_check(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        strict: Annotated[bool, typer.Option("--strict", help="Fallar también ante avisos (ej. imagen sin digest).")] = False,
    ) -> None:
        ns = SimpleNamespace(stack_action="check", path=path or Path.cwd(), strict=strict)
        run_action(ctx, "stack", ns, execute_stack)

    @subapp.command("dockerfile", help="Generar un Dockerfile reproducible y endurecido (USER odoo, sin secretos).")
    def cmd_dockerfile(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        base_image: Annotated[str, typer.Option("--base-image", help="Imagen base opcional con @sha256:...")] = "",
        output: Annotated[Optional[Path], typer.Option("--output", help="Archivo de destino dentro del proyecto.")] = None,
        force: Annotated[bool, typer.Option("--force", help="Sobrescribir Dockerfile existente.")] = False,
        strict: Annotated[bool, typer.Option("--strict", help="Exigir imagen base con digest @sha256:...")] = False,
    ) -> None:
        ns = SimpleNamespace(stack_action="dockerfile", path=path or Path.cwd(), base_image=base_image, output=output, force=force, strict=strict)
        run_action(ctx, "stack", ns, execute_stack)

    @subapp.command("export", help="Exportar comprimido de producción (.tar.gz + .env) con Multi-stage, autodetección de versión y asistente interactivo.")
    def cmd_export(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument(help="Carpeta del proyecto o workspace (por defecto la actual).")] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo (se autodetecta desde el proyecto, manifiestos o Dockerfile).")] = "",
        interactive: Annotated[bool, typer.Option("-i", "--interactive", help="Preguntar cada configuración paso a paso y guardarla en .env / .odoo-dev-deploy.json.")] = False,
        profile: Annotated[Optional[Literal["docker", "cloud", "bigdata"]], typer.Option("--profile", help="Topología: docker (todo-en-uno), cloud (PostgreSQL separado) o bigdata (alto volumen sin ClickHouse obligatorio).")] = None,
        cpus: Annotated[Optional[float], typer.Option("--cpus", help="vCPU del servidor/nodo para calcular odoo.conf y límites.")] = None,
        ram_gb: Annotated[Optional[float], typer.Option("--ram-gb", help="RAM en GiB del servidor/nodo para calcular odoo.conf y límites.")] = None,
        pg_ram_gb: Annotated[Optional[float], typer.Option("--pg-ram-gb", help="RAM en GiB dedicada a PostgreSQL cuando está separado.")] = None,
        local_db: Annotated[Optional[bool], typer.Option("--local-db", help="Incluir contenedor PostgreSQL en Compose también en perfil bigdata.")] = None,
        db_name: Annotated[str, typer.Option("--db-name", help="Nombre de base de datos por defecto en .env.production.")] = "",
        db_host: Annotated[str, typer.Option("--db-host", help="Host privado de PostgreSQL (perfiles cloud/bigdata).")] = "",
        http_port: Annotated[int, typer.Option("--http-port", help="Puerto HTTP local detrás del proxy TLS (1024-65535).")] = 0,
        with_ci: Annotated[Optional[bool], typer.Option("--with-ci", help="Incluir plantillas CI/CD (GitHub Actions, GitLab y audit-release.sh con Trivy).")] = None,
        with_k8s: Annotated[Optional[bool], typer.Option("--with-k8s", help="Incluir manifiestos Kubernetes endurecidos (Deployment, ConfigMap, Secret, NetworkPolicy).")] = None,
        save_config: Annotated[bool, typer.Option("--save-config", help="Guardar preferencias no secretas en .odoo-dev-deploy.json para futuros redeploys.")] = False,
        skip_security_check: Annotated[bool, typer.Option("--skip-security-check", help="Omitir la puerta de seguridad pre-export (solo borrador, prohibido con --strict).")] = False,
        output: Annotated[Optional[Path], typer.Option("--output", help="Ruta o carpeta destino para el .tar.gz y .env.production.example.")] = None,
        name: Annotated[str, typer.Option("--name", help="Nombre técnico del paquete (por defecto el nombre de la carpeta).")] = "",
        base_image: Annotated[str, typer.Option("--base-image", help="Imagen Docker base (recomendado con @sha256:...).")] = "",
        pg_image: Annotated[str, typer.Option("--pg-image", help="Imagen de PostgreSQL (por defecto postgres:17-alpine).")] = "postgres:17-alpine",
        strict: Annotated[bool, typer.Option("--strict", help="Exigir digests @sha256:..., dependencias == y cero avisos de seguridad.")] = False,
        force: Annotated[bool, typer.Option("--force", help="Sobrescribir archivos exportados si ya existen.")] = False,
    ) -> None:
        state = get_state(ctx)
        target_path = (path or Path.cwd()).expanduser().resolve()
        ns = SimpleNamespace(
            stack_action="export",
            path=target_path,
            odoo_version=odoo_version,
            profile=profile,
            cpus=cpus,
            ram_gb=ram_gb,
            pg_ram_gb=pg_ram_gb,
            local_db=local_db,
            db_name=db_name,
            db_host=db_host,
            http_port=http_port,
            gevent_port=0,
            with_ci=with_ci,
            with_k8s=with_k8s,
            save_config=save_config,
            skip_security_check=skip_security_check,
            output=output,
            name=name,
            base_image=base_image,
            pg_image=pg_image,
            strict=strict,
            force=force,
        )
        explicit_flags = any(x is not None for x in (profile, cpus, ram_gb, pg_ram_gb, local_db, with_ci, with_k8s)) or bool(db_name or db_host or http_port)
        auto_wizard = (not state.no_input and not state.json and sys.stdin.isatty() and not explicit_flags)
        if interactive and state.no_input:
            raise UsageError("No puedes combinar --interactive con --no-input.")
        if interactive or auto_wizard:
            _run_export_wizard(target_path, ns)
        run_action(ctx, "stack", ns, execute_bundle)

    return subapp


def _build_maintain_app() -> OdooTyper:
    subapp = OdooTyper(
        help="Mantenimiento local: actualización -u selectiva, auditoría i18n y snapshots BD+filestore.",
        invoke_without_command=True,
    )

    @subapp.callback()
    def cmd_default(ctx: typer.Context) -> None:
        if ctx.invoked_subcommand is None:
            ns = SimpleNamespace(maintain_action=None, path=Path.cwd(), addon="", lang="", strict=False)
            run_action(ctx, "maintain", ns, execute_maintain)

    @subapp.command("upgrade", help="Detectar módulos cambiados y preparar/ejecutar actualización -u selectiva.")
    def cmd_upgrade(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        base: Annotated[str, typer.Option("--base", help="Referencia Git base para detectar módulos modificados.")] = "HEAD",
        addons: Annotated[str, typer.Option("--addons", help="Lista explícita de addons separados por coma.")] = "",
        run: Annotated[bool, typer.Option("--run", help="Ejecutar la actualización en el workspace local.")] = False,
    ) -> None:
        ns = SimpleNamespace(maintain_action="upgrade", path=path or Path.cwd(), base=base, addons=addons, run=run)
        run_action(ctx, "maintain", ns, execute_maintain)

    @subapp.command("i18n", help="Auditar archivos i18n/*.po (sin traducir, fuzzy, msgid duplicados, idioma faltante).")
    def cmd_i18n(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        addon: Annotated[str, typer.Option("--addon", help="Limitar al nombre técnico de un addon.")] = "",
        lang: Annotated[str, typer.Option("--lang", help="Comprobar que existe i18n/<lang>.po (ej. es).")] = "",
        strict: Annotated[bool, typer.Option("--strict", help="Fallar también ante cadenas sin traducir o fuzzy.")] = False,
    ) -> None:
        ns = SimpleNamespace(maintain_action="i18n", path=path or Path.cwd(), addon=addon, lang=lang, strict=strict)
        run_action(ctx, "maintain", ns, execute_maintain)

    @subapp.command("snapshot", help="Planificar respaldo coordinado BD + filestore o verificar huellas SHA-256.")
    def cmd_snapshot(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        output: Annotated[Optional[Path], typer.Option("--output", help="Carpeta destino para el respaldo local.")] = None,
        verify: Annotated[Optional[Path], typer.Option("--verify", help="Verificar huellas SHA-256 de una carpeta de respaldo.")] = None,
    ) -> None:
        ns = SimpleNamespace(maintain_action="snapshot", path=path or Path.cwd(), output=output, verify=verify)
        run_action(ctx, "maintain", ns, execute_maintain)

    return subapp


def _build_probe_app() -> OdooTyper:
    subapp = OdooTyper(
        help="Inspeccionar una instancia Odoo viva en solo lectura (XML-RPC y JSON-2).",
        invoke_without_command=True,
    )

    @subapp.callback()
    def cmd_default(ctx: typer.Context) -> None:
        if ctx.invoked_subcommand is None:
            run_action(ctx, "probe", SimpleNamespace(probe_action=None), execute_probe)

    @subapp.command("profile", help="Gestionar perfiles locales de solo lectura (sin guardar secretos).")
    def cmd_profile(
        ctx: typer.Context,
        profile_op: Annotated[Literal["list", "add", "remove"], typer.Argument()] = "list",
        profile_name: Annotated[str, typer.Argument(help="Nombre corto del perfil, ej. dev19.")] = "",
        url: Annotated[str, typer.Option("--url", help="URL base de Odoo.")] = "",
        db: Annotated[str, typer.Option("--db", help="Base de datos de Odoo.")] = "",
        env_var: Annotated[Optional[str], typer.Option("--token-env", help="Nombre de la variable de entorno del secreto.")] = None,
        login: Annotated[str, typer.Option("--login", help="Usuario de Odoo (opcional en JSON-2).")] = "",
        protocol: Annotated[Literal["auto", "json2", "xmlrpc"], typer.Option("--protocol")] = "auto",
    ) -> None:
        ns = SimpleNamespace(
            probe_action="profile", profile_op=profile_op, profile_name=profile_name,
            url=url, db=db, token_env=env_var or "", login=login, protocol=protocol,
        )
        run_action(ctx, "probe", ns, execute_probe)

    @subapp.command("check", help="Confirmar versión del servidor, protocolo y acceso de solo lectura.")
    def cmd_check(
        ctx: typer.Context,
        profile: Annotated[str, typer.Option("--profile", help="Perfil guardado en probe-profiles.json.")] = "",
        url: Annotated[str, typer.Option("--url", help="URL base de Odoo (http:// solo loopback o https://).")] = "",
        db: Annotated[str, typer.Option("--db", help="Nombre de la base de datos.")] = "",
        env_var: Annotated[Optional[str], typer.Option("--token-env", help="Variable de entorno con API key o contraseña.")] = None,
        login: Annotated[str, typer.Option("--login", help="Usuario de Odoo (requerido en XML-RPC).")] = "",
        protocol: Annotated[Literal["", "auto", "json2", "xmlrpc"], typer.Option("--protocol", help="auto, json2 (19+) o xmlrpc (15–18).")] = "",
        timeout: Annotated[int, typer.Option("--timeout", help="Tiempo límite en segundos (3–60).")] = 20,
    ) -> None:
        ns = SimpleNamespace(probe_action="check", profile=profile, url=url, db=db, token_env=env_var or "", login=login, protocol=protocol, timeout=timeout)
        run_action(ctx, "probe", ns, execute_probe)

    @subapp.command("modules", help="Listar módulos y versiones instaladas en la instancia.")
    def cmd_modules(
        ctx: typer.Context,
        profile: Annotated[str, typer.Option("--profile", help="Perfil guardado en probe-profiles.json.")] = "",
        url: Annotated[str, typer.Option("--url", help="URL base de Odoo (http:// solo loopback o https://).")] = "",
        db: Annotated[str, typer.Option("--db", help="Nombre de la base de datos.")] = "",
        env_var: Annotated[Optional[str], typer.Option("--token-env", help="Variable de entorno con API key o contraseña.")] = None,
        login: Annotated[str, typer.Option("--login", help="Usuario de Odoo (requerido en XML-RPC).")] = "",
        protocol: Annotated[Literal["", "auto", "json2", "xmlrpc"], typer.Option("--protocol", help="auto, json2 (19+) o xmlrpc (15–18).")] = "",
        timeout: Annotated[int, typer.Option("--timeout", help="Tiempo límite en segundos (3–60).")] = 20,
        state: Annotated[Literal["installed", "uninstalled", "to upgrade", "all"], typer.Option("--state")] = "installed",
        filter_text: Annotated[str, typer.Option("--filter", help="Filtrar por nombre técnico.")] = "",
        limit: Annotated[int, typer.Option("--limit")] = 50,
    ) -> None:
        ns = SimpleNamespace(probe_action="modules", profile=profile, url=url, db=db, token_env=env_var or "", login=login, protocol=protocol, timeout=timeout, state=state, filter_text=filter_text, limit=limit)
        run_action(ctx, "probe", ns, execute_probe)

    @subapp.command("fields", help="Inspeccionar campos reales (fields_get) de un modelo.")
    def cmd_fields(
        ctx: typer.Context,
        model: Annotated[str, typer.Argument(help="Nombre técnico del modelo, ej. res.partner.")],
        profile: Annotated[str, typer.Option("--profile", help="Perfil guardado en probe-profiles.json.")] = "",
        url: Annotated[str, typer.Option("--url", help="URL base de Odoo (http:// solo loopback o https://).")] = "",
        db: Annotated[str, typer.Option("--db", help="Nombre de la base de datos.")] = "",
        env_var: Annotated[Optional[str], typer.Option("--token-env", help="Variable de entorno con API key o contraseña.")] = None,
        login: Annotated[str, typer.Option("--login", help="Usuario de Odoo (requerido en XML-RPC).")] = "",
        protocol: Annotated[Literal["", "auto", "json2", "xmlrpc"], typer.Option("--protocol", help="auto, json2 (19+) o xmlrpc (15–18).")] = "",
        timeout: Annotated[int, typer.Option("--timeout", help="Tiempo límite en segundos (3–60).")] = 20,
        filter_text: Annotated[str, typer.Option("--filter", help="Filtrar por nombre o etiqueta.")] = "",
    ) -> None:
        ns = SimpleNamespace(probe_action="fields", model=model, profile=profile, url=url, db=db, token_env=env_var or "", login=login, protocol=protocol, timeout=timeout, filter_text=filter_text)
        run_action(ctx, "probe", ns, execute_probe)

    @subapp.command("view", help="Leer la arquitectura XML efectiva (get_view) de un modelo.")
    def cmd_view(
        ctx: typer.Context,
        model: Annotated[str, typer.Argument(help="Nombre técnico del modelo, ej. sale.order.")],
        view_type: Annotated[Literal["form", "list", "tree", "kanban", "search", "graph", "pivot", "calendar", "activity"], typer.Option("--type")] = "form",
        profile: Annotated[str, typer.Option("--profile", help="Perfil guardado en probe-profiles.json.")] = "",
        url: Annotated[str, typer.Option("--url", help="URL base de Odoo (http:// solo loopback o https://).")] = "",
        db: Annotated[str, typer.Option("--db", help="Nombre de la base de datos.")] = "",
        env_var: Annotated[Optional[str], typer.Option("--token-env", help="Variable de entorno con API key o contraseña.")] = None,
        login: Annotated[str, typer.Option("--login", help="Usuario de Odoo (requerido en XML-RPC).")] = "",
        protocol: Annotated[Literal["", "auto", "json2", "xmlrpc"], typer.Option("--protocol", help="auto, json2 (19+) o xmlrpc (15–18).")] = "",
        timeout: Annotated[int, typer.Option("--timeout", help="Tiempo límite en segundos (3–60).")] = 20,
    ) -> None:
        ns = SimpleNamespace(probe_action="view", model=model, view_type=view_type, profile=profile, url=url, db=db, token_env=env_var or "", login=login, protocol=protocol, timeout=timeout)
        run_action(ctx, "probe", ns, execute_probe)

    @subapp.command("search", help="Consultar registros acotados en solo lectura (search_read).")
    def cmd_search(
        ctx: typer.Context,
        model: Annotated[str, typer.Argument(help="Nombre técnico del modelo, ej. res.partner.")],
        domain: Annotated[str, typer.Option("--domain", help='Dominio JSON, ej. \'[["is_company","=",true]]\'.')] = "[]",
        fields: Annotated[str, typer.Option("--fields", help="Campos separados por coma.")] = "id,display_name",
        limit: Annotated[int, typer.Option("--limit")] = 20,
        profile: Annotated[str, typer.Option("--profile", help="Perfil guardado en probe-profiles.json.")] = "",
        url: Annotated[str, typer.Option("--url", help="URL base de Odoo (http:// solo loopback o https://).")] = "",
        db: Annotated[str, typer.Option("--db", help="Nombre de la base de datos.")] = "",
        env_var: Annotated[Optional[str], typer.Option("--token-env", help="Variable de entorno con API key o contraseña.")] = None,
        login: Annotated[str, typer.Option("--login", help="Usuario de Odoo (requerido en XML-RPC).")] = "",
        protocol: Annotated[Literal["", "auto", "json2", "xmlrpc"], typer.Option("--protocol", help="auto, json2 (19+) o xmlrpc (15–18).")] = "",
        timeout: Annotated[int, typer.Option("--timeout", help="Tiempo límite en segundos (3–60).")] = 20,
    ) -> None:
        ns = SimpleNamespace(probe_action="search", model=model, domain=domain, fields=fields, limit=limit, profile=profile, url=url, db=db, token_env=env_var or "", login=login, protocol=protocol, timeout=timeout)
        run_action(ctx, "probe", ns, execute_probe)

    return subapp


def register(app: OdooTyper) -> None:
    app.add_typer(_build_workspace_app(), name="workspace")
    app.add_typer(_build_stack_app(), name="stack")
    app.add_typer(_build_maintain_app(), name="maintain")
    app.add_typer(_build_probe_app(), name="probe")

    @app.command("panel", help="Centro visual web en Owl 3 (solo lectura): ambiente, DevOps, grafo, seguridad y tests.")
    def cmd_panel(
        ctx: typer.Context,
        path: Annotated[str, typer.Argument(help="Carpeta del proyecto, mono-ambiente, Hub o addons (por defecto '.').")] = ".",
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo (ej. 18 o 19; se detecta sola en un workspace o Hub).")] = "",
        export: Annotated[str, typer.Option("--export", help="Guardar el panel Owl 3 autocontenido en un archivo .html offline (0600).")] = "",
        serve: Annotated[bool, typer.Option("--serve", help="Levantar el servidor local de solo lectura en http://127.0.0.1:PUERTO.")] = False,
        host: Annotated[str, typer.Option("--host", help="Interfaz loopback local (solo 127.0.0.1, localhost o ::1).")] = "127.0.0.1",
        port: Annotated[int, typer.Option("--port", help="Puerto HTTP local en loopback (por defecto 8765).")] = 8765,
        executive: Annotated[bool, typer.Option("--executive", help="Abrir el resumen ejecutivo con --serve --open.")] = False,
        open_browser: Annotated[bool, typer.Option("--open", help="Abrir el navegador local automáticamente al iniciar --serve.")] = False,
    ) -> None:
        state = get_state(ctx)
        ns = SimpleNamespace(path=path, odoo_version=odoo_version, export=export, serve=serve, host=host, port=port, open=open_browser, executive=executive)
        run_action(ctx, "panel", ns, execute_panel, prompts=not state.no_input and serve)

    @app.command("audit-compose", help="Revisar la seguridad de Compose desde la entrada estándar.")
    def cmd_audit_compose(
        ctx: typer.Context,
        image: Annotated[str, typer.Option("--image", help="Imagen esperada con repositorio y digest SHA-256.")],
        platform: Annotated[str, typer.Option("--platform", help="Plataforma de destino, por ejemplo linux/amd64.")],
        odoo_service: Annotated[str, typer.Option("--odoo-service")] = "odoo",
    ) -> None:
        state = get_state(ctx)
        if sys.stdin.isatty() and (state.no_input or state.json or state.dry_run):
            raise UsageError("Falta el JSON de Compose en la entrada estándar.")

        def _exec(a):
            try:
                return read_compose_report(a)
            except (ValueError, TypeError, AttributeError, RecursionError) as exc:
                raise UsageError("Invalid Compose JSON") from exc

        run_action(ctx, "audit-compose", SimpleNamespace(image=image, platform=platform, odoo_service=odoo_service), _exec)
