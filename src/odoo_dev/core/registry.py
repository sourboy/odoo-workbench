"""Explicit fail-fast Operation Registry shared across CLI, TUI, Panel, and MCP."""
from __future__ import annotations

from dataclasses import dataclass
from inspect import signature
from typing import Callable, Iterable

from .contracts import Effect, ParamSpec, Result

AUDIENCES = frozenset({"business", "junior", "mid", "senior"})


@dataclass(frozen=True)
class Operation:
    name: str
    handler: Callable[..., Result]
    effect: Effect
    panel: str
    mcp: bool = False
    mcp_name: str = ""
    aliases: tuple[str, ...] = ()
    local_only: tuple[str, ...] = ()
    audience: tuple[str, ...] = ("business", "junior", "mid", "senior")
    params: tuple[ParamSpec, ...] = ()
    help: str = ""
    capability: str = ""

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("El nombre de la operación no puede estar vacío.")
        if self.mcp and self.effect is not Effect.READ:
            raise ValueError(f"{self.name}: solo las operaciones Effect.READ pueden publicarse en MCP.")
        unknown_aud = set(self.audience) - AUDIENCES
        if unknown_aud:
            raise ValueError(f"{self.name}: audiencias desconocidas: {sorted(unknown_aud)}.")
        sig_params = set(signature(self.handler).parameters)
        missing_local = [p for p in self.local_only if p not in sig_params]
        if missing_local:
            raise ValueError(f"{self.name}: parámetros local_only inexistentes en handler: {missing_local}.")
        missing_specs = [p.name for p in self.params if p.name not in sig_params]
        if missing_specs:
            raise ValueError(f"{self.name}: ParamSpec inexistentes en handler: {missing_specs}.")

    @property
    def required_capability(self) -> str:
        if self.capability:
            return self.capability
        if self.effect is Effect.READ:
            return ""
        return "create"

    def param_spec(self, name: str) -> ParamSpec | None:
        for spec in self.params:
            if spec.name == name:
                return spec
        return None


class Registry:
    """Explicit container of declared operations (avoids hidden import-order globals)."""

    def __init__(self) -> None:
        self._ops: dict[str, Operation] = {}
        self._aliases: dict[str, str] = {}

    def register(self, op: Operation) -> Operation:
        if op.name in self._ops or op.name in self._aliases:
            raise ValueError(f"Operación duplicada en Registry: {op.name!r}.")
        for alias in op.aliases:
            if alias in self._ops or alias in self._aliases or alias == op.name:
                raise ValueError(f"Alias duplicado en Registry: {alias!r}.")
        self._ops[op.name] = op
        for alias in op.aliases:
            self._aliases[alias] = op.name
        return op

    def operation(
        self,
        name: str,
        *,
        effect: Effect,
        panel: str,
        mcp: bool = False,
        mcp_name: str = "",
        aliases: tuple[str, ...] = (),
        local_only: tuple[str, ...] = (),
        audience: tuple[str, ...] = ("business", "junior", "mid", "senior"),
        params: tuple[ParamSpec, ...] = (),
        help: str = "",
        capability: str = "",
    ) -> Callable[[Callable[..., Result]], Callable[..., Result]]:
        def decorator(fn: Callable[..., Result]) -> Callable[..., Result]:
            self.register(
                Operation(
                    name=name,
                    handler=fn,
                    effect=effect,
                    panel=panel,
                    mcp=mcp,
                    mcp_name=mcp_name,
                    aliases=aliases,
                    local_only=local_only,
                    audience=audience,
                    params=params,
                    help=help or (fn.__doc__ or "").strip().splitlines()[0] if (help or fn.__doc__) else "",
                    capability=capability,
                )
            )
            return fn

        return decorator

    def get(self, name: str) -> Operation:
        canonical = self._aliases.get(name, name)
        try:
            return self._ops[canonical]
        except KeyError:
            raise ValueError(f"Operación desconocida: {name!r}.") from None

    def all(self) -> tuple[Operation, ...]:
        return tuple(self._ops.values())

    def mcp_operations(self) -> tuple[Operation, ...]:
        return tuple(op for op in self._ops.values() if op.mcp)

    def for_audience(self, level: str) -> tuple[Operation, ...]:
        return tuple(op for op in self._ops.values() if level in op.audience)

    def panels(self) -> dict[str, list[Operation]]:
        grouped: dict[str, list[Operation]] = {}
        for op in self._ops.values():
            grouped.setdefault(op.panel, []).append(op)
        return grouped

    def extend(self, ops: Iterable[Operation]) -> None:
        for op in ops:
            self.register(op)
