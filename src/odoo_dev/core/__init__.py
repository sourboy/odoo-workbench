"""Pure transport-independent core for Odoo Workbench operations."""
from .contracts import Effect, Exit, Finding, ParamSpec, Result
from .dispatcher import dispatch, exit_code_for_exception
from .registry import Operation, Registry

__all__ = [
    "Effect",
    "Exit",
    "Finding",
    "Operation",
    "ParamSpec",
    "Registry",
    "Result",
    "dispatch",
    "exit_code_for_exception",
]
