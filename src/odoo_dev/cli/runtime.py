"""Shared Typer + Rich runtime primitives for the CLI adapter layer."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import sys
from types import SimpleNamespace
from typing import Annotated, Any, Callable, Literal, Optional

import typer
from typer.core import TyperCommand, TyperGroup

try:
    from typer import _click as click_lib
except ImportError:  # pragma: no cover - Typer < 0.29
    import click as click_lib

from ..agent_output import FORMATS, RELEASE, decision, serialize
from ..brand import version_banner
from ..cli_help import HINTS, UsageError, help_page, installed_version
from ..cli_views import SUMMARIES, VIEWS as TEXT_VIEWS, present, summary_text
from ..project_profile import apply_profile


@dataclass
class RuntimeState:
    json: bool = False
    text: bool = False
    format: str = ""
    no_input: bool = False
    dry_run: bool = False
    format_flags: int = 0

    def merge(
        self,
        *,
        json_flag: bool = False,
        text_flag: bool = False,
        fmt: str | None = None,
        no_input: bool = False,
        dry_run: bool = False,
    ) -> None:
        if json_flag:
            self.json = True
            self.format_flags += 1
        if text_flag:
            self.text = True
            self.format_flags += 1
        if fmt:
            self.format = fmt
            self.format_flags += 1
        if no_input:
            self.no_input = True
        if dry_run:
            self.dry_run = True

    def finalize(self) -> None:
        if self.format_flags > 1:
            raise UsageError("Elige un solo formato.")
        if self.format:
            self.json = self.format != "human"
            self.text = self.format == "human"
        self.no_input = self.no_input or self.json or self.dry_run


def get_state(ctx: click_lib.Context) -> RuntimeState:
    root = ctx.find_root()
    if not isinstance(root.obj, RuntimeState):
        root.obj = RuntimeState()
    return root.obj


def _version_callback(ctx: click_lib.Context, _param: click_lib.Parameter, value: bool) -> None:
    if value and not ctx.resilient_parsing:
        print(version_banner(installed_version()))
        ctx.exit(0)


def _flag_callback(field: str):
    def _cb(ctx: click_lib.Context, _param: click_lib.Parameter, value: Any) -> Any:
        if ctx.resilient_parsing:
            return value
        state = get_state(ctx)
        if field == "json" and value:
            state.merge(json_flag=True)
        elif field == "text" and value:
            state.merge(text_flag=True)
        elif field == "format" and value:
            state.merge(fmt=str(value))
        elif field == "no_input" and value:
            state.merge(no_input=True)
        elif field == "dry_run" and value:
            state.merge(dry_run=True)
        return value

    return _cb


@lru_cache(maxsize=2)
def _common_params(*, is_root: bool) -> tuple[Any, ...]:
    tmp = typer.Typer(add_completion=False)
    if is_root:
        @tmp.command()
        def _root(
            version: Annotated[
                bool,
                typer.Option("--version", is_eager=True, expose_value=False, callback=_version_callback, help=HINTS["version"]),
            ] = False,
        ) -> None:
            pass
    else:
        @tmp.command()
        def _leaf(
            version: Annotated[
                bool,
                typer.Option("--version", is_eager=True, expose_value=False, callback=_version_callback, help=HINTS["version"]),
            ] = False,
            json_flag: Annotated[
                bool,
                typer.Option("--json", expose_value=False, callback=_flag_callback("json"), help=HINTS["json"]),
            ] = False,
            text_flag: Annotated[
                bool,
                typer.Option("--text", expose_value=False, callback=_flag_callback("text"), help="Salida para personas."),
            ] = False,
            fmt: Annotated[
                Optional[Literal["human", "json", "compact", "toon"]],
                typer.Option(
                    "--format",
                    expose_value=False,
                    callback=_flag_callback("format"),
                    help="compact resume decisiones en JSON. toon usa los mismos datos.",
                ),
            ] = None,
            no_input: Annotated[
                bool,
                typer.Option("--no-input", expose_value=False, callback=_flag_callback("no_input"), help="Sin asistentes interactivos. No autoriza acciones."),
            ] = False,
            dry_run: Annotated[
                bool,
                typer.Option("--dry-run", expose_value=False, callback=_flag_callback("dry_run"), help="Vista previa sin aplicar cambios, usar Docker ni consultar Context7."),
            ] = False,
        ) -> None:
            pass
    return tuple(typer.main.get_command(tmp).params)


def _inject_common(params: list[Any], *, is_root: bool) -> list[Any]:
    existing = {opt for p in params for opt in getattr(p, "opts", ())}
    injected = [p for p in _common_params(is_root=is_root) if not (set(getattr(p, "opts", ())) & existing)]
    return [*params, *injected]


class OdooDevCommand(TyperCommand):
    """Typer command with shared global flags and Spanish Rich help."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.params = _inject_common(list(self.params), is_root=False)

    def get_help(self, ctx: click_lib.Context) -> str:
        return help_page(self, prog=ctx.command_path).rstrip()


class OdooDevGroup(TyperGroup):
    """Typer group with shared global flags, command aliases and Spanish Rich help."""

    def __init__(self, *args: Any, aliases: dict[str, str] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._aliases: dict[str, str] = dict(aliases or {})
        is_root = self.name in ("odoo-dev", None)
        self.params = _inject_common(list(self.params), is_root=is_root)

    def get_command(self, ctx: click_lib.Context, cmd_name: str) -> click_lib.Command | None:
        target = self._aliases.get(cmd_name, cmd_name)
        return super().get_command(ctx, target)

    def get_help(self, ctx: click_lib.Context) -> str:
        return help_page(self, prog=ctx.command_path).rstrip()


class OdooTyper(typer.Typer):
    """Typer application preconfigured with OdooDevGroup and OdooDevCommand."""

    def __init__(
        self,
        *,
        name: str | None = None,
        help: str | None = None,
        invoke_without_command: bool = False,
        aliases: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> None:
        self._aliases = dict(aliases or {})
        super().__init__(
            name=name,
            help=help,
            cls=OdooDevGroup,
            invoke_without_command=invoke_without_command,
            add_completion=False,
            pretty_exceptions_enable=False,
            context_settings={"help_option_names": ["-h", "--help"]},
            **kwargs,
        )

    def command(self, name: str | None = None, *, cls=None, **kwargs: Any):
        return super().command(name=name, cls=cls or OdooDevCommand, **kwargs)

    def add_typer(self, typer_instance: typer.Typer, *, cls=None, **kwargs: Any) -> None:
        super().add_typer(typer_instance, cls=cls or OdooDevGroup, **kwargs)


def build_click_app(app: OdooTyper, *, prog: str = "odoo-dev") -> OdooDevGroup:
    """Compile an OdooTyper app into its Click Group with aliases attached."""
    cmd = typer.main.get_command(app)
    cmd.name = prog
    if isinstance(cmd, OdooDevGroup) and getattr(app, "_aliases", None):
        cmd._aliases.update(app._aliases)
    return cmd  # type: ignore[return-value]


def output_result(
    action: str,
    result: Any,
    *,
    state: RuntimeState,
    failed: bool,
    version: str = "",
) -> None:
    """Render output in human (Rich), json, compact or toon format."""
    if state.format in ("compact", "toon"):
        data = decision(action, result, failed=failed, version=version, dry_run=state.dry_run)
        print(serialize(data, state.format))
        return
    if state.json:
        print(serialize(result, "json"))
        return
    human = state.text or sys.stdout.isatty()
    if isinstance(result, dict) and "error" in result:
        print(present(action, result, stream=sys.stderr), file=sys.stderr, end="")
        return
    if human and state.dry_run:
        print("  ◇  Vista previa · Sin cambios")
        if isinstance(result, dict) and result.get("skipped"):
            print("     Opciones omitidas · " + ", ".join(result["skipped"]))
    if human and action in TEXT_VIEWS:
        print(present(action, result), end="")
    elif action in SUMMARIES and (not isinstance(result, dict) or "error" not in result):
        print(summary_text(action, result, human))
    elif human and isinstance(result, dict):
        from ..cli_views import details

        print(details(action, result), end="")
    elif not isinstance(result, str):
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result)


DRY_RUN_FLAGS = (
    "run",
    "register",
    "save",
    "context7",
    "dashboard",
    "obsidian",
    "output",
    "receipt_dir",
    "graphify",
)


def run_action(
    ctx: click_lib.Context,
    action: str,
    ns: SimpleNamespace,
    handler: Callable[[SimpleNamespace], Any],
    *,
    uses_project: bool = False,
    needs_series: bool = False,
    prompts: bool = False,
    before_run: Callable[[SimpleNamespace], Any] | None = None,
) -> Any:
    """Unified command lifecycle: profile, dry-run guard, spinner, error capture and output."""
    state = get_state(ctx)
    state.finalize()
    ns.action = action
    ns.json = state.json
    ns.text = state.text
    ns.format = state.format
    ns.no_input = state.no_input
    ns.dry_run = state.dry_run
    ns.uses_project = uses_project
    ns.needs_series = needs_series
    if not hasattr(ns, "no_project"):
        ns.no_project = False

    skipped: list[str] = []
    if state.dry_run:
        for key in DRY_RUN_FLAGS:
            val = getattr(ns, key, None)
            if val:
                skipped.append("--" + key.replace("_", "-"))
                setattr(ns, key, False if isinstance(val, bool) else None)

    try:
        if action == "scaffold" and not getattr(ns, "no_project", False):
            from .project_picker import resolve_workspace_scaffold_path

            resolve_workspace_scaffold_path(ns)
        apply_profile(ns)
        if needs_series and not getattr(ns, "odoo_version", ""):
            resolved = False
            if not state.no_input and not state.json:
                from .project_picker import interactive_resolve_project

                resolved = interactive_resolve_project(action, ns)
            if not resolved and not getattr(ns, "odoo_version", ""):
                raise UsageError("required --odoo-version")
        preference = before_run(ns) if before_run else None
        from ..console import progress

        title = (ctx.command.help or action).rstrip(".")
        with progress(title, enabled=not (state.json or prompts) and sys.stdout.isatty()):
            result = handler(ns)
        if preference and isinstance(result, dict):
            result["workflow"] = {k: preference[k] for k in ("workflow", "steps")}
        if isinstance(result, str):
            if result.startswith("ERROR"):
                result = {"error": result}
            elif result.startswith(("{", "[")) and action != "scaffold":
                try:
                    result = json.loads(result)
                except ValueError:
                    pass
    except UsageError:
        raise
    except (ValueError, OSError, TypeError, RecursionError, SyntaxError) as exc:
        result = {"error": str(exc)}
        if action in RELEASE:
            result.update(ok=False, release_status="blocked")

    if state.dry_run and isinstance(result, dict):
        result["dry_run"] = True
        if skipped:
            result["skipped"] = skipped
        if action == "gate":
            result.update(ok=False, release_status="blocked")
            if "error" not in result:
                result.setdefault("errors", []).append("Una vista previa no autoriza la entrega.")

    failed = isinstance(result, dict) and ("error" in result or result.get("ok") is False)
    output_result(
        action,
        result,
        state=state,
        failed=failed,
        version=getattr(ns, "odoo_version", ""),
    )
    if failed:
        raise SystemExit(1)
    return result
