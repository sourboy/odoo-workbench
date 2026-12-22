"""Typer CLI adapter that projects pure core Registry operations into CLI commands."""
from __future__ import annotations

import functools
import inspect
import sys
from typing import Annotated, Any, Literal

import typer

from ..agent_output import serialize
from ..console import Screen
from ..core.contracts import Exit, Result
from ..core.dispatcher import dispatch, exit_code_for_exception
from ..core.registry import Operation, Registry
from .runtime import OdooTyper, get_state


def _render_human(op: Operation, result: Result) -> str:
    ui = Screen()
    ui.banner(f"{op.name} · {op.panel}")
    badge_map = {
        "ok": ("CORRECTO", "good"),
        "pending": ("VISTA PREVIA", "info"),
        "blocked": ("BLOQUEADO", "bad"),
        "error": ("ERROR", "bad"),
    }
    label, tone = badge_map.get(result.status, (result.status.upper(), "info"))
    ui.badge(label, tone)
    ui.line(result.summary)
    if result.findings:
        ui.heading(f"Hallazgos ({len(result.findings)})")
        for item in result.findings[:25]:
            row = item if isinstance(item, dict) else item.__dict__
            loc = row.get("file", "")
            if row.get("line"):
                loc = f"{loc}:{row['line']}"
            sev = str(row.get("severity", "warning")).upper()
            ui.line(f"[{sev}] {loc} · {row.get('rule', '')} · {row.get('message', '')}")
        if len(result.findings) > 25:
            ui.line(f"... y {len(result.findings) - 25} hallazgo(s) más (usa --format json).")
    if result.data.get("archive"):
        ui.heading("Entrega generada")
        ui.pair("Comprimido", result.data["archive"])
        ui.pair("Plantilla .env", result.data.get("env_file", ""))
        if result.data.get("sizing"):
            o = result.data["sizing"]["odoo"]
            p = result.data["sizing"]["postgresql"]
            ui.pair("Dimensionamiento", f"workers={o['workers']} · db_maxconn={o['db_maxconn']} · PG shared_buffers={p['shared_buffers']}")
    if result.not_run:
        ui.heading("Sin ejecutar")
        for step in result.not_run:
            ui.line(f"· {step}")
    if result.next:
        ui.heading("Siguiente paso")
        ui.line(result.next, color="1;36")
    return str(ui)


def _emit_result(op: Operation, result: Result, fmt: str) -> None:
    if fmt == "human":
        sys.stdout.write(_render_human(op, result))
        return
    sys.stdout.write(serialize(result.to_dict(), fmt))


def as_typer_command(registry: Registry, op: Operation):
    """Build a Typer-compatible command callback from a pure Operation declaration."""
    sig = inspect.signature(op.handler, eval_str=True)

    @functools.wraps(op.handler)
    def run(ctx: typer.Context, *, output_format: str = "", **kwargs: Any) -> None:
        state = get_state(ctx)
        if output_format:
            state.merge(fmt=output_format)
        state.finalize()
        effective_fmt = state.format or ("json" if state.json else "human")
        if state.dry_run and "apply" in kwargs:
            kwargs["apply"] = False
        try:
            res = dispatch(registry, op.name, kwargs, readonly=False)
        except Exception as exc:
            code = exit_code_for_exception(exc)
            err = Result(
                status="error",
                summary=str(exc),
                exit_code=code,
            )
            if effective_fmt != "human":
                sys.stdout.write(serialize(err.to_dict(), effective_fmt))
            else:
                sys.stderr.write(f"Error ({code.name}) · {exc}\n")
            raise SystemExit(int(code)) from None

        _emit_result(op, res, effective_fmt)
        code = res.exit_code if res.exit_code is not None else Exit.OK
        if code != Exit.OK:
            raise SystemExit(int(code))

    params: list[inspect.Parameter] = [
        inspect.Parameter("ctx", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=typer.Context)
    ]
    for name, param in sig.parameters.items():
        spec = op.param_spec(name)
        ann = param.annotation if param.annotation is not inspect.Parameter.empty else str
        if spec and spec.kind == "argument":
            annotated = Annotated[ann, typer.Argument(help=spec.help)]
            params.append(param.replace(kind=inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=annotated))
        else:
            opt_names = [f"--{name.replace('_', '-')}"]
            if spec and spec.short:
                opt_names.insert(0, spec.short)
            help_text = spec.help if spec else ""
            annotated = Annotated[ann, typer.Option(*opt_names, help=help_text)]
            params.append(param.replace(kind=inspect.Parameter.KEYWORD_ONLY, annotation=annotated))

    fmt_param = inspect.Parameter(
        "output_format",
        inspect.Parameter.KEYWORD_ONLY,
        default="",
        annotation=Annotated[
            Literal["", "human", "json", "compact", "toon"],
            typer.Option("--format", help="Formato de salida: human, json, compact o toon."),
        ],
    )
    params.append(fmt_param)
    run.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    run.__annotations__ = {p.name: p.annotation for p in params}
    if hasattr(run, "__wrapped__"):
        del run.__wrapped__
    return run


def register_registry_commands(app: OdooTyper, registry: Registry) -> None:
    """Attach every operation in `registry` to a Typer application."""
    for op in registry.all():
        app.command(
            op.name,
            help=op.help,
            rich_help_panel=op.panel,
        )(as_typer_command(registry, op))
