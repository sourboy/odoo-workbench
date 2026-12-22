"""Root Typer application assembly and CLI entry point."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any

import typer

try:
    from typer import _click as click
except ImportError:  # pragma: no cover - Typer < 0.29
    import click

from .. import api
from ..cli_help import UsageError, installed_version, usage_error
from ..core.ops_daily import build_default_registry
from .adapter import register_registry_commands
from .commands import analysis, knowledge, onboarding, ops, planning
from .runtime import OdooTyper, build_click_app, get_state


def create_app() -> OdooTyper:
    root_app = OdooTyper(
        name="odoo-dev",
        help="Odoo Dev CLI.",
        invoke_without_command=True,
        aliases={
            "scaffold-addon": "scaffold",
            "new": "scaffold",
        },
    )

    @root_app.callback()
    def _root_callback(ctx: typer.Context) -> None:
        if ctx.invoked_subcommand is None:
            from ..console import welcome

            print(welcome(installed_version(), len(dict(api._all_skills())), len(api.OPERATIONS)), end="")

    onboarding.register(root_app)
    planning.register(root_app)
    analysis.register(root_app)
    ops.register(root_app)
    knowledge.register(root_app)
    register_registry_commands(root_app, build_default_registry())
    return root_app


app = create_app()


class _TyperParserAdapter:
    """Thin introspection/parse adapter over the compiled Typer/Click command tree."""

    def __init__(self, command: Any) -> None:
        self.command = command
        self.prog = command.name or "odoo-dev"

    def parse_args(self, argv: list[str]) -> SimpleNamespace:
        ctx = self.command.make_context(self.prog, list(argv), resilient_parsing=False)
        state = get_state(ctx)
        current: Any = self.command
        current_ctx = ctx
        action = ""
        sub_name = ""
        while hasattr(current, "commands"):
            pending = getattr(current_ctx, "protected_args", None) or getattr(current_ctx, "_protected_args", None) or []
            if not pending and current_ctx.args:
                pending = list(current_ctx.args)
                extra: list[str] = []
            else:
                extra = list(current_ctx.args)
            if not pending:
                break
            cmd_name = pending[0]
            rest = list(pending[1:]) + extra
            next_cmd = current.get_command(current_ctx, cmd_name)
            if next_cmd is None:
                raise UsageError(f"Unknown command: {cmd_name}")
            if not action:
                action = next_cmd.name or cmd_name
            else:
                sub_name = next_cmd.name or cmd_name
            current_ctx = next_cmd.make_context(cmd_name, rest, parent=current_ctx, resilient_parsing=False)
            current = next_cmd

        state.finalize()
        params: dict[str, Any] = dict(current_ctx.params)
        if action in ("wiki", "learn"):
            params["mode"] = sub_name
        elif action == "workspace":
            params["operation"] = sub_name or None
        elif action == "probe":
            params["probe_action"] = sub_name or None
        elif action == "stack":
            params["stack_action"] = sub_name or None
        elif action == "maintain":
            params["maintain_action"] = sub_name or None
        if action == "graph":
            target = params.pop("target", None)
            if params.get("path") is None:
                params["symbol"] = None
                params["path"] = Path(target)
            else:
                params["symbol"] = target
        if action == "wiki" and "case_id" in params:
            params["id"] = params.pop("case_id")
        if action == "panel" and "open_browser" in params:
            params["open"] = params.pop("open_browser")
        if action == "workspace" and "hub_path" in params:
            params["hub"] = params.pop("hub_path")

        return SimpleNamespace(
            action=action,
            json=state.json,
            text=state.text,
            format=state.format,
            no_input=state.no_input,
            dry_run=state.dry_run,
            **params,
        )


def parser() -> _TyperParserAdapter:
    """Return a parser adapter backed by the Typer/Click command tree."""
    return _TyperParserAdapter(build_click_app(app))


def main(argv=None):
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        if (sys.stdin.isatty() and sys.stdout.isatty() and os.getenv("TERM") != "dumb"
                and "NO_COLOR" not in os.environ and os.getenv("ODOO_WORKBENCH_UI") != "classic"
                and sys.stdout is sys.__stdout__):
            from .desk import Desk

            Desk().run()
            return
        from ..console import welcome

        print(welcome(installed_version(), len(dict(api._all_skills())), len(api.OPERATIONS)), end="")
        if sys.stdin.isatty() and sys.stdout.isatty():
            from .workbench import start

            start(build_click_app(app), show_logo=False)
        return
    root_cmd = build_click_app(app)
    try:
        root_cmd.main(args=argv, prog_name="odoo-dev", standalone_mode=False)
    except (click.ClickException, UsageError) as exc:
        extra_hint = ""
        if "odoo-version" in str(exc):
            from .project_picker import configured_projects

            projects = configured_projects()
            if projects:
                names = ", ".join(f"{p['name']} ({p['series']})" for p in projects[:5])
                extra_hint = f"Proyectos configurados: {names} · Usa 'odoo-dev workspace list' para ver sus carpetas."
        usage_error(root_cmd, argv, exc, extra_hint=extra_hint)
    except typer.Exit as exc:
        if exc.exit_code != 0:
            raise SystemExit(exc.exit_code) from None
