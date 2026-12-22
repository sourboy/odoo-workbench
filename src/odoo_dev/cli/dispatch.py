"""Application-layer command dispatcher bridging CLI inputs to pure engine modules."""
from importlib.util import find_spec
import inspect
import json
import math
import sys
from typing import Any, Callable

from .. import api
from ..agent_output import compact_plan
from ..brand import PRODUCT_NAME
from ..cli_help import UsageError, installed_version
from ..operations import engine
from ..project_profile import initialize
from ..skill_install import BUNDLED
from ..validate import validate_catalog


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


def _handle_docs(args):
    from ..manual import lookup, render

    manual = lookup(args.topic)
    return manual if args.json else render(manual)


def _handle_setup(args):
    from ..onboarding import setup

    return setup(not args.no_input)


def _handle_wiki(args):
    from ..wiki import execute as execute_wiki

    return execute_wiki(args)


def _handle_learn(args):
    from ..learning import execute as learn

    return learn(args)


def _handle_workspace(args):
    from ..workspace_cli import execute_workspace

    return execute_workspace(args)


def _handle_panel(args):
    from ..panel import execute as execute_panel

    return execute_panel(args)


def _handle_guard(args):
    from ..guard import export_guard

    return export_guard(args.directory, args.odoo_version, dry_run=args.dry_run)


def _handle_workflow(args):
    from ..workflows import workflow

    result = workflow(args.task, args.choose, args.steps, args.record_count, args.config)
    if args.save:
        from ..onboarding import save_workflow

        save_workflow(args.save, result)
    return result


def _handle_sources(args):
    from ..sources import list_sources

    return list_sources(args.folder, getattr(args, "odoo_version", ""), register=args.register)


def _handle_verify(args):
    return engine.execute("verify", args.odoo_version, source=args.source, project=args.path,
                          model=args.model, methods=args.method, fields=args.field, addons=args.addon,
                          previous_version=args.from_version, previous_source=args.from_source,
                          before=args.before, online=args.context7)


def _handle_risk(args):
    return engine.read("risk", args.path, args.odoo_version, count=args.record_count,
                       before=args.before, previous_version=args.from_version, strict=args.strict)


def _handle_preflight_or_analyze(args):
    detailed = args.action == "analyze"
    extra = dict(graphify=args.graphify, dashboard=args.dashboard, vault=args.obsidian,
                 online=args.context7) if detailed else {}
    return engine.execute("assess", args.path, args.odoo_version, source=args.source,
                          previous_version=args.from_version, previous_source=args.from_source,
                          choice=args.workflow, config=args.config, count=args.record_count,
                          before=args.before, base=args.base, detailed=detailed, **extra)


def _handle_gate(args):
    from ..gate import delivery_gate

    return delivery_gate(
        args.path,
        args.odoo_version,
        source=args.source,
        before=args.before,
        count=args.record_count,
        previous_version=args.from_version,
        previous_source=args.from_source,
        choice=args.workflow,
        config=args.config,
        artifact=args.artifact,
        evidence=args.evidence,
        receipt_dir=args.receipt_dir,
    )


def _handle_doctor(_args):
    result = validate_catalog()
    adapters = {name: find_spec(name) is not None for name in ("mcp", "docker")}
    return {
        **result,
        "ok": not result["errors"],
        "product": PRODUCT_NAME,
        "python": sys.version.split()[0],
        "adapters_installed": adapters,
        "surfaces": {
            "cli": True,
            "panel": True,
            "skills": BUNDLED.is_file(),
            "mcp": adapters["mcp"],
        },
        "version": installed_version(),
        "operations": len(api.OPERATIONS),
        "catalog_roots": [str(path) for path in api.SKILL_ROOTS],
    }


def _handle_install(args):
    from ..install_cli import install_guides

    return install_guides(args)


def _handle_init(args):
    return initialize(args.path, args.odoo_version, args.workflow, args.steps, dry_run=args.dry_run)


def _handle_update(args):
    return engine.execute("update", names=args.agent, local=args.local, apply=args.apply and not args.dry_run)


def _handle_audit_compose(args):
    from ..deployment import read_report

    try:
        return read_report(args)
    except (ValueError, TypeError, AttributeError, RecursionError) as exc:
        raise UsageError("Invalid Compose JSON") from exc


def _handle_probe(args):
    from ..probe import execute as execute_probe

    return execute_probe(args)


def _handle_stack(args):
    from ..stack import execute as execute_stack

    return execute_stack(args)


def _handle_maintain(args):
    from ..maintain import execute as execute_maintain

    return execute_maintain(args)


def _handle_ask(args):
    from ..local_ai import ask_ollama

    return ask_ollama(
        args.question,
        version=getattr(args, "odoo_version", ""),
        model=args.model,
        host=args.host,
        timeout=args.timeout,
        dry_run=args.dry_run,
    )


def _handle_ux(args):
    from ..guidance import version_profile
    from ..ux import experience_plan

    result = experience_plan(
        args.task,
        "read",
        version_profile(args.odoo_version),
        view=args.view,
        widget=args.widget,
        field_type=args.field_type.lower(),
        source="" if args.local else args.source,
    )
    result["ok"] = result["status"] == "guidance"
    return result


def _handle_design(args):
    from ..engineering import engineering_plan
    from ..sources import series
    from ..workflows import workflow

    flow = workflow(args.task, args.workflow, args.steps, args.record_count, args.config)
    return engineering_plan(args.task, series(args.odoo_version), flow, args.record_count)


def _handle_review(args):
    return engine.read(args.action, args.path, args.odoo_version, strict=args.strict)


def _handle_graph(args):
    if (args.mode == "impact") != bool(args.symbol):
        raise ValueError("Usa graph build RUTA o graph impact SÍMBOLO RUTA.")
    return engine.execute("graph", args.path, args.odoo_version, graphify=args.graphify,
                          symbol=args.symbol, depth=args.depth, output=args.output)


def _handle_plan(args):
    version = getattr(args, "odoo_version", "")
    plan = json.loads(api.get_development_blueprint(args.task, version, args.record_count, args.operation))
    if (args.config or args.workflow) and "error" not in plan:
        from ..deliberation import deliberation
        from ..workflows import workflow

        plan["workflow"] = workflow(args.task, args.workflow, count=args.record_count, config=args.config)
        plan["challenge"] = deliberation(
            args.task,
            plan["workflow"]["workflow"],
            plan["workload"]["operation"],
            args.record_count,
        )
    if args.full and "error" not in plan:
        from ..engineering import engineering_plan

        plan["engineering"] = engineering_plan(args.task, version, plan["workflow"], args.record_count)
    if args.full or "error" in plan:
        return plan
    return compact_plan(plan)


def _handle_read(args):
    version = getattr(args, "odoo_version", "")
    if args.reference:
        return api.read_skill_reference(args.skill, args.reference, version)
    if args.section:
        return api.get_skill_section(args.skill, args.section, version)
    return api.read_skill(args.skill, version)


def _handle_impact(args):
    return engine.execute("impact", args.path, args.odoo_version, before=args.before,
                          base=args.base if args.before is None else None, strict=args.strict, run=args.run)


def _handle_scaffold(args):
    return engine.execute("scaffold", args.path, args.odoo_version, dry_run=args.dry_run)


def _handle_test(args):
    from ..lab import test_addon

    return test_addon(args.path, args.odoo_version, args.dependency, run=args.run)


HANDLERS: dict[str, Callable[[Any], Any]] = {
    "docs": _handle_docs,
    "setup": _handle_setup,
    "wiki": _handle_wiki,
    "learn": _handle_learn,
    "workspace": _handle_workspace,
    "panel": _handle_panel,
    "guard": _handle_guard,
    "workflow": _handle_workflow,
    "sources": _handle_sources,
    "verify": _handle_verify,
    "risk": _handle_risk,
    "preflight": _handle_preflight_or_analyze,
    "analyze": _handle_preflight_or_analyze,
    "gate": _handle_gate,
    "doctor": _handle_doctor,
    "install": _handle_install,
    "init": _handle_init,
    "update": _handle_update,
    "audit-compose": _handle_audit_compose,
    "probe": _handle_probe,
    "stack": _handle_stack,
    "maintain": _handle_maintain,
    "ask": _handle_ask,
    "instructions": lambda _args: BUNDLED.read_text(encoding="utf-8"),
    "tools": lambda _args: {name: str(inspect.signature(fn)) for name, fn in api.OPERATIONS.items()},
    "call": lambda args: call(args.name, args.arguments),
    "ux": _handle_ux,
    "design": _handle_design,
    "security": _handle_review,
    "style": _handle_review,
    "graph": _handle_graph,
    "plan": _handle_plan,
    "search": lambda args: api.find_skill_for_task(args.task, getattr(args, "odoo_version", "")),
    "debug": lambda args: api.get_debugging_plan(args.task, getattr(args, "odoo_version", "")),
    "reuse": lambda args: api.find_existing_addons(args.task, getattr(args, "odoo_version", "")),
    "read": _handle_read,
    "inspect": lambda args: engine.read("inspect", args.path, full=args.full),
    "impact": _handle_impact,
    "review": _handle_review,
    "validate-addon": lambda args: api.validate_addon(str(args.path), args.odoo_version),
    "scaffold": _handle_scaffold,
    "test": _handle_test,
}


def execute(args):
    """Dispatch a command namespace to its corresponding pure engine use case."""
    handler = HANDLERS.get(args.action)
    if handler is None:
        raise ValueError("Unsupported command")
    return handler(args)
