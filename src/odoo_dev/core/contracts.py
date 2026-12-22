"""Transport-independent contracts: semantic exit codes, effects, findings, and unified Result."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum, IntEnum
from typing import Any


class Exit(IntEnum):
    OK = 0
    BLOCKED = 1
    USAGE = 2
    ENVIRONMENT = 3
    DENIED = 4


class Effect(str, Enum):
    READ = "read"
    WRITE = "write"
    RELEASE = "release"


@dataclass(frozen=True)
class ParamSpec:
    """Declarative metadata for a single operation parameter."""

    name: str
    kind: str = "option"  # "argument" | "option"
    help: str = ""
    short: str = ""


@dataclass(frozen=True)
class Finding:
    """Single structured issue reported by any analysis or gate operation."""

    rule: str
    severity: str  # "error" | "warning" | "info"
    file: str
    message: str
    line: int | None = None
    fix_hint: str | None = None


@dataclass
class Result:
    """Unified return contract shared across CLI, TUI, Panel Web, and MCP."""

    status: str  # "ok" | "blocked" | "pending" | "error"
    summary: str
    findings: list[Finding | dict[str, Any]] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    not_run: list[str] = field(default_factory=list)
    next: str | None = None
    exit_code: Exit | None = None

    def __post_init__(self) -> None:
        if self.status not in ("ok", "blocked", "pending", "error"):
            raise ValueError(f"Estado Result inválido: {self.status!r}.")
        if self.exit_code is None:
            if self.status == "blocked":
                self.exit_code = Exit.BLOCKED
            elif self.status == "error":
                self.exit_code = Exit.ENVIRONMENT
            else:
                self.exit_code = Exit.OK

    def to_dict(self) -> dict[str, Any]:
        raw_findings = [
            asdict(item) if isinstance(item, Finding) else dict(item)
            for item in self.findings
        ]
        return {
            "ok": self.status in ("ok", "pending"),
            "status": self.status,
            "summary": self.summary,
            "exit_code": int(self.exit_code if self.exit_code is not None else Exit.OK),
            "findings": raw_findings,
            "data": dict(self.data),
            "not_run": list(self.not_run),
            "next": self.next,
        }
