"""Static analysis, verification, impact, security, style, test and delivery gate commands."""
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

import typer

try:
    from typer import _click as click
except ImportError:  # pragma: no cover - Typer < 0.29
    import click

from ...cli_help import UsageError
from ..dispatch import execute
from ..runtime import OdooTyper, run_action


def _maybe_prepare_lab(ns: SimpleNamespace):
    if getattr(ns, "run", False) and not ns.no_input and sys.stdin.isatty():
        from ...onboarding import prepare_lab

        return prepare_lab(ns.path, ns.odoo_version, config=getattr(ns, "config", None))
    return None


def register(app: OdooTyper) -> None:
    @app.command("inspect", help="Explorar módulos y dependencias del proyecto.")
    def cmd_inspect(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        full: Annotated[bool, typer.Option("--full")] = False,
    ) -> None:
        run_action(ctx, "inspect", SimpleNamespace(path=path or Path.cwd(), full=full), execute)

    @app.command("debug", help="Organizar el diagnóstico de un error.")
    def cmd_debug(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
    ) -> None:
        run_action(ctx, "debug", SimpleNamespace(task=task, odoo_version=odoo_version, no_project=no_project), execute, uses_project=True)

    @app.command("review", help="Revisar módulos sin ejecutar su código.")
    def cmd_review(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        strict: Annotated[bool, typer.Option("--strict", help="Fallar también ante avisos.")] = False,
    ) -> None:
        ns = SimpleNamespace(path=path or Path.cwd(), odoo_version=odoo_version, no_project=no_project, strict=strict)
        run_action(ctx, "review", ns, execute, uses_project=True, needs_series=True)

    @app.command("security", help="Revisar permisos CSV y prácticas defensivas en Python.")
    def cmd_security(
        ctx: typer.Context,
        path: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        strict: Annotated[bool, typer.Option("--strict")] = False,
    ) -> None:
        ns = SimpleNamespace(path=path, odoo_version=odoo_version, no_project=no_project, strict=strict)
        run_action(ctx, "security", ns, execute, uses_project=True, needs_series=True)

    @app.command("style", help="Revisar convenciones OCA de código, traducciones, XML y manifiesto.")
    def cmd_style(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        strict: Annotated[bool, typer.Option("--strict", help="Fallar también ante avisos de estilo OCA.")] = False,
    ) -> None:
        ns = SimpleNamespace(path=path or Path.cwd(), odoo_version=odoo_version, no_project=no_project, strict=strict)
        run_action(ctx, "style", ns, execute, uses_project=True, needs_series=True)

    @app.command("validate-addon", help="Comprobar un módulo individual.")
    def cmd_validate_addon(
        ctx: typer.Context,
        path: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
    ) -> None:
        ns = SimpleNamespace(path=path, odoo_version=odoo_version, no_project=no_project)
        run_action(ctx, "validate-addon", ns, execute, uses_project=True, needs_series=True)

    @app.command("graph", help="Mapa local de dependencias Odoo y consumidores.")
    def cmd_graph(
        ctx: typer.Context,
        mode: Annotated[Literal["build", "impact"], typer.Argument()],
        target: Annotated[str, typer.Argument(metavar="RUTA")],
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        depth: Annotated[int, typer.Option("--depth")] = 2,
        graphify: Annotated[bool, typer.Option("--graphify", help="Agrupar el grafo con Graphify local.")] = False,
        output: Annotated[Optional[Path], typer.Option("--output", help="Nuevo JSON privado fuera de Git.")] = None,
    ) -> None:
        if path is None:
            symbol, resolved_path = None, Path(target)
        else:
            symbol, resolved_path = target, path
        ns = SimpleNamespace(
            mode=mode, symbol=symbol, path=resolved_path, odoo_version=odoo_version,
            no_project=no_project, depth=depth, graphify=graphify, output=output,
        )
        run_action(ctx, "graph", ns, execute, uses_project=True, needs_series=True)

    @app.command("impact", help="Identificar módulos y reportes afectados.")
    def cmd_impact(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        base: Annotated[str, typer.Option("--base", help="Revisión local de Git. Por defecto, HEAD.")] = "HEAD",
        before: Annotated[Optional[Path], typer.Option("--before", help="Carpeta anterior. Alternativa a --base.")] = None,
        strict: Annotated[bool, typer.Option("--strict", help="Fallar también ante riesgos o falta de pruebas.")] = False,
        run: Annotated[bool, typer.Option("--run", help="Probar juntos los módulos afectados en Docker local.")] = False,
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
    ) -> None:
        if before is not None and ctx.get_parameter_source("base") == click.core.ParameterSource.COMMANDLINE:
            raise UsageError("Estas opciones son incompatibles. Elige solo una.")
        ns = SimpleNamespace(
            path=path or Path.cwd(), odoo_version=odoo_version, no_project=no_project,
            base=base, before=before, strict=strict, run=run, config=config,
        )
        run_action(ctx, "impact", ns, execute, uses_project=True, needs_series=True, before_run=_maybe_prepare_lab)

    @app.command("verify", help="Comprobar usos de un proyecto o consultar un modelo en las fuentes locales.")
    def cmd_verify(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        before: Annotated[Optional[Path], typer.Option("--before", help="Carpeta con los addons de la revisión anterior.")] = None,
        from_version: Annotated[str, typer.Option("--from-version")] = "",
        source: Annotated[str, typer.Option("--source", help="Raíz de la fuente de destino.")] = "",
        from_source: Annotated[str, typer.Option("--from-source", help="Raíz de la fuente de origen.")] = "",
        model: Annotated[str, typer.Option("--model")] = "",
        addon: Annotated[Optional[list[str]], typer.Option("--addon")] = None,
        method: Annotated[Optional[list[str]], typer.Option("--method")] = None,
        field: Annotated[Optional[list[str]], typer.Option("--field")] = None,
        context7: Annotated[bool, typer.Option("--context7", help="Consultar documentación pública de la serie por red.")] = False,
    ) -> None:
        ns = SimpleNamespace(
            path=path, odoo_version=odoo_version, no_project=no_project, before=before,
            from_version=from_version, source=source, from_source=from_source, model=model,
            addon=list(addon or []), method=list(method or []), field=list(field or []), context7=context7,
        )
        run_action(ctx, "verify", ns, execute, uses_project=True, needs_series=True)

    @app.command("risk", help="Evaluar riesgos para la base, filestore y volumen.")
    def cmd_risk(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        before: Annotated[Optional[Path], typer.Option("--before", help="Carpeta con los addons de la revisión anterior.")] = None,
        from_version: Annotated[str, typer.Option("--from-version")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        strict: Annotated[bool, typer.Option("--strict")] = False,
    ) -> None:
        ns = SimpleNamespace(
            path=path or Path.cwd(), odoo_version=odoo_version, no_project=no_project,
            before=before, from_version=from_version, record_count=record_count, strict=strict,
        )
        run_action(ctx, "risk", ns, execute, uses_project=True, needs_series=True)

    @app.command("preflight", help="Revisar fuentes, cambios, riesgos y pruebas pendientes antes de entregar.")
    def cmd_preflight(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        before: Annotated[Optional[Path], typer.Option("--before", help="Carpeta con los addons de la revisión anterior.")] = None,
        from_version: Annotated[str, typer.Option("--from-version")] = "",
        source: Annotated[str, typer.Option("--source", help="Raíz de la fuente de destino.")] = "",
        from_source: Annotated[str, typer.Option("--from-source", help="Raíz de la fuente de origen.")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        base: Annotated[Optional[str], typer.Option("--base", help="Commit local contra el que comparar. Alternativa a --before.")] = None,
        workflow: Annotated[str, typer.Option("--workflow")] = "",
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
    ) -> None:
        ns = SimpleNamespace(
            path=path or Path.cwd(), odoo_version=odoo_version, no_project=no_project, before=before,
            from_version=from_version, source=source, from_source=from_source, record_count=record_count,
            base=base, workflow=workflow, config=config,
        )
        run_action(ctx, "preflight", ns, execute, uses_project=True, needs_series=False)

    @app.command("analyze", help="Combinar revisión, plan por skills y grafo local. Salidas opcionales y privadas.")
    def cmd_analyze(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        before: Annotated[Optional[Path], typer.Option("--before", help="Carpeta con los addons de la revisión anterior.")] = None,
        from_version: Annotated[str, typer.Option("--from-version")] = "",
        source: Annotated[str, typer.Option("--source", help="Raíz de la fuente de destino.")] = "",
        from_source: Annotated[str, typer.Option("--from-source", help="Raíz de la fuente de origen.")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        context7: Annotated[bool, typer.Option("--context7", help="Consultar documentación pública de la serie por red.")] = False,
        dashboard: Annotated[Optional[Path], typer.Option("--dashboard", help="Crear un HTML privado fuera de Git.")] = None,
        obsidian: Annotated[Optional[Path], typer.Option("--obsidian", help="Bóveda privada para una nota anónima.")] = None,
        graphify: Annotated[bool, typer.Option("--graphify", help="Agrupar el grafo con Graphify local.")] = False,
        base: Annotated[Optional[str], typer.Option("--base", help="Commit local contra el que comparar. Alternativa a --before.")] = None,
        workflow: Annotated[str, typer.Option("--workflow")] = "",
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
    ) -> None:
        ns = SimpleNamespace(
            path=path or Path.cwd(), odoo_version=odoo_version, no_project=no_project, before=before,
            from_version=from_version, source=source, from_source=from_source, record_count=record_count,
            context7=context7, dashboard=dashboard, obsidian=obsidian, graphify=graphify,
            base=base, workflow=workflow, config=config,
        )
        run_action(ctx, "analyze", ns, execute, uses_project=True, needs_series=False)

    @app.command("gate", help="Bloquear la entrega si faltan controles o evidencias del candidato.")
    def cmd_gate(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = ...,  # type: ignore[assignment]
        before: Annotated[Optional[Path], typer.Option("--before", help="Carpeta con los addons de la revisión anterior.")] = None,
        from_version: Annotated[str, typer.Option("--from-version")] = "",
        source: Annotated[str, typer.Option("--source", help="Raíz de la fuente de destino.")] = "",
        from_source: Annotated[str, typer.Option("--from-source", help="Raíz de la fuente de origen.")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        workflow: Annotated[str, typer.Option("--workflow")] = "",
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
        artifact: Annotated[str, typer.Option("--artifact", help="sha256:… del artefacto de entrega.")] = "",
        evidence: Annotated[Optional[Path], typer.Option("--evidence", help="Informe firmado por CI de confianza.")] = None,
        receipt_dir: Annotated[Optional[Path], typer.Option("--receipt-dir", help="Solo en CI, guardar aprobaciones para el complemento.")] = None,
    ) -> None:
        ns = SimpleNamespace(
            path=path or Path.cwd(), odoo_version=odoo_version, before=before, from_version=from_version,
            source=source, from_source=from_source, record_count=record_count, workflow=workflow,
            config=config, artifact=artifact, evidence=evidence, receipt_dir=receipt_dir,
        )
        run_action(ctx, "gate", ns, execute)

    @app.command("test", help="Preparar o ejecutar pruebas aisladas en Docker.")
    def cmd_test(
        ctx: typer.Context,
        path: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        run: Annotated[bool, typer.Option("--run", help="Ejecutar el módulo en contenedores temporales.")] = False,
        dependency: Annotated[Optional[list[Path]], typer.Option("--dependency", help="Módulo local adicional. Repetible.")] = None,
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
    ) -> None:
        ns = SimpleNamespace(
            path=path, odoo_version=odoo_version, no_project=no_project,
            run=run, dependency=list(dependency or []), config=config,
        )
        run_action(ctx, "test", ns, execute, uses_project=True, needs_series=True, before_run=_maybe_prepare_lab)
