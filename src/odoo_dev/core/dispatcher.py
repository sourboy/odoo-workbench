"""Single permission-enforcing middleware for executing registered operations."""
from __future__ import annotations

from inspect import signature
from typing import Any

from ..access import require
from .contracts import Effect, Exit, Result
from .registry import Operation, Registry


def _is_preview(bound_args: dict[str, Any]) -> bool:
    return (
        bound_args.get("dry_run") is True
        or bound_args.get("apply") is False
        or bound_args.get("run") is False
    )


def exit_code_for_exception(exc: BaseException) -> Exit:
    if isinstance(exc, PermissionError):
        return Exit.DENIED
    if isinstance(exc, (ValueError, TypeError)):
        return Exit.USAGE
    if isinstance(exc, OSError):
        return Exit.ENVIRONMENT
    return Exit.ENVIRONMENT


def dispatch(
    registry: Registry,
    name: str,
    kwargs: dict[str, Any] | None = None,
    *,
    readonly: bool = False,
) -> Result:
    """Validate channel constraints, role capability, and execute an operation."""
    op: Operation = registry.get(name)
    if readonly and op.effect is not Effect.READ:
        raise PermissionError(f"{op.name}: operación no disponible en canal de solo lectura.")

    bound = signature(op.handler).bind(**(kwargs or {}))
    bound.apply_defaults()
    arguments = dict(bound.arguments)

    if readonly and any(arguments.get(param) for param in op.local_only):
        raise PermissionError(f"{op.name}: opción solo disponible en canal local.")

    if op.effect is not Effect.READ and not _is_preview(arguments):
        cap = op.required_capability
        if cap:
            require(cap)

    result = op.handler(**arguments)
    if not isinstance(result, Result):
        raise TypeError(f"{op.name}: el handler debe devolver core.Result.")
    return result
