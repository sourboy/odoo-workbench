"""Planning, design, reuse, UX, scaffold and guard Typer commands."""
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

import typer

from ...cli_help import UsageError
from ...ux import VIEWS as UX_VIEWS
from ..dispatch import execute
from ..runtime import OdooTyper, run_action


UxViewChoice = Literal[("", *UX_VIEWS, "tree")]  # type: ignore[valid-type]


def register(app: OdooTyper) -> None:
    @app.command("plan", help="Planificar un cambio y comparar alternativas.")
    def cmd_plan(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
        workflow: Annotated[str, typer.Option("--workflow")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        operation: Annotated[str, typer.Option("--operation")] = "read",
        full: Annotated[bool, typer.Option("--full")] = False,
    ) -> None:
        ns = SimpleNamespace(
            task=task, odoo_version=odoo_version, no_project=no_project, config=config,
            workflow=workflow, record_count=record_count, operation=operation, full=full,
        )
        run_action(ctx, "plan", ns, execute, uses_project=True, needs_series=False)

    @app.command("design", help="Diseñar etapas, pruebas y evidencia de un cambio.")
    def cmd_design(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        workflow: Annotated[str, typer.Option("--workflow")] = "",
        steps: Annotated[str, typer.Option("--steps")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
    ) -> None:
        ns = SimpleNamespace(
            task=task, odoo_version=odoo_version, no_project=no_project,
            workflow=workflow, steps=steps, record_count=record_count, config=config,
        )
        run_action(ctx, "design", ns, execute, uses_project=True, needs_series=True)

    @app.command("reuse", help="Buscar módulos nativos o de la OCA.")
    def cmd_reuse(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
    ) -> None:
        run_action(ctx, "reuse", SimpleNamespace(task=task, odoo_version=odoo_version, no_project=no_project), execute, uses_project=True)

    @app.command("ux", help="Recomendar distribución y widgets nativos según la serie y la tarea.")
    def cmd_ux(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()] = "",
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        view: Annotated[UxViewChoice, typer.Option("--view")] = "",
        widget: Annotated[str, typer.Option("--widget", help="Nombre técnico del widget a contrastar.")] = "",
        field_type: Annotated[str, typer.Option("--field-type", help="Tipo ORM, por ejemplo selection o many2one.")] = "",
        local: Annotated[bool, typer.Option("--local", help="Comparar con la fuente registrada.")] = False,
        source: Annotated[Optional[str], typer.Option("--source", help="Comparar con otra distribución local de la misma serie.")] = None,
    ) -> None:
        if local and source:
            raise UsageError("Estas opciones son incompatibles. Elige solo una.")
        ns = SimpleNamespace(
            task=task, odoo_version=odoo_version, no_project=no_project,
            view=view, widget=widget, field_type=field_type, local=local, source=source,
        )
        run_action(ctx, "ux", ns, execute, uses_project=True, needs_series=True)

    @app.command("scaffold", help="Crear la estructura de un módulo nuevo.")
    def cmd_scaffold(
        ctx: typer.Context,
        path: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
    ) -> None:
        ns = SimpleNamespace(path=path, odoo_version=odoo_version, no_project=no_project)
        run_action(ctx, "scaffold", ns, execute, uses_project=True, needs_series=True)

    @app.command("guard", help="Crear el complemento de instalación para Aplicaciones de Odoo 17–19.")
    def cmd_guard(
        ctx: typer.Context,
        directory: Annotated[Path, typer.Argument(help="Directorio de addons de destino.")],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")],
    ) -> None:
        run_action(ctx, "guard", SimpleNamespace(directory=directory, odoo_version=odoo_version), execute)
