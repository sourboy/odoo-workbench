"""Internal operation catalog. Public transports retain separate explicit allowlists."""
from dataclasses import dataclass
from inspect import signature
from types import MappingProxyType
from typing import Callable

from ..access import require
from ..bundle import export_bundle
from ..environment_status import monitor
from ..lab import test_addon
from ..risk import assess_risk
from ..scaffold import create_addon
from ..skill_install import sync_skills
from ..workbench_state import incremental
from ..workspace import check
from . import analysis, website


@dataclass(frozen=True)
class Operation:
    handler: Callable
    # Only operations explicitly marked query may be called by read().
    query: bool = False
    local_only: tuple[str, ...] = ()
    capability: str = ""


def _update(*, names=(), local=False, apply=False, expected=None):
    return sync_skills(names, local=local, apply=apply, existing_only=True, expected=expected)


def _test_run(path, version, dependencies=(), *, run=False):
    return test_addon(path, version, dependencies, run=run)


CATALOG = MappingProxyType({
    "website-audit": Operation(website.audit, query=True),
    "inspect": Operation(analysis.inspect, query=True),
    "validate-addon": Operation(analysis.validate, query=True),
    "review": Operation(analysis.review, query=True),
    "security": Operation(analysis.security, query=True),
    "style": Operation(analysis.style, query=True),
    "overview": Operation(analysis.overview, query=True),
    "risk": Operation(assess_risk, query=True),
    "verify": Operation(analysis.verify, query=True, local_only=("online",)),
    "graph": Operation(analysis.graph, query=True, local_only=("graphify", "output")),
    "impact": Operation(analysis.impact, query=True, local_only=("run", "base")),
    "assess": Operation(analysis.assess, query=True,
                        local_only=("base", "graphify", "dashboard", "vault", "online", "config")),
    "workspace-check": Operation(check, query=True),
    "scaffold": Operation(create_addon, capability="create"),
    "test-run": Operation(_test_run, capability="create"),
    "release-export": Operation(export_bundle, capability="create"),
    "update": Operation(_update, capability="update"),
    "incremental": Operation(incremental),
    "monitor": Operation(monitor),
})


def _dispatch(name, args, kwargs, *, readonly):
    try:
        op = CATALOG[name]
    except KeyError:
        raise ValueError(f"Operación desconocida: {name}") from None
    if readonly and not op.query:
        raise PermissionError("Esta operación requiere el canal local.")
    params = signature(op.handler).bind(*args, **kwargs)
    params.apply_defaults()
    if readonly and any(params.arguments[k] for k in op.local_only):
        raise PermissionError("Opción no disponible en modo de lectura.")
    if op.capability:
        preview = (
            params.arguments.get("dry_run") is True
            or params.arguments.get("apply") is False
            or params.arguments.get("run") is False
        )
        if not preview:
            require(op.capability)
    return op.handler(*params.args, **params.kwargs)


def read(name, /, *args, **kwargs):
    """Reject mutations, optional exports, external tools and online options."""
    return _dispatch(name, args, kwargs, readonly=True)


def execute(name, /, *args, **kwargs):
    """For trusted local commands only. Handlers also enforce their write policy."""
    return _dispatch(name, args, kwargs, readonly=False)
