"""Tests for the pure core operation registry, contracts, and permission dispatcher (Phase 1)."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from odoo_dev.core.contracts import Effect, Exit, Finding, ParamSpec, Result
from odoo_dev.core.dispatcher import dispatch, exit_code_for_exception
from odoo_dev.core.registry import Operation, Registry


class CoreRegistryTests(unittest.TestCase):
    def test_mcp_rejects_write_and_release_operations_fail_fast(self):
        reg = Registry()

        def mutate(path: str = ".", apply: bool = False) -> Result:
            return Result(status="ok", summary="done")

        with self.assertRaises(ValueError):
            reg.register(Operation(name="bad_write", handler=mutate, effect=Effect.WRITE, panel="Test", mcp=True))
        with self.assertRaises(ValueError):
            reg.register(Operation(name="bad_release", handler=mutate, effect=Effect.RELEASE, panel="Test", mcp=True))

    def test_duplicate_name_alias_and_invalid_local_only_rejected(self):
        reg = Registry()

        def reader(path: str = ".", series: str = "19.0") -> Result:
            return Result(status="ok", summary="ok")

        reg.register(Operation(name="check", aliases=("chk",), handler=reader, effect=Effect.READ, panel="Diario", mcp=True))

        with self.assertRaises(ValueError):
            reg.register(Operation(name="check", handler=reader, effect=Effect.READ, panel="Diario"))
        with self.assertRaises(ValueError):
            reg.register(Operation(name="other", aliases=("chk",), handler=reader, effect=Effect.READ, panel="Diario"))
        with self.assertRaises(ValueError):
            reg.register(
                Operation(
                    name="bad_local",
                    handler=reader,
                    effect=Effect.READ,
                    panel="Diario",
                    mcp=True,
                    local_only=("nonexistent_param",),
                )
            )

    def test_dispatcher_enforces_readonly_local_only_and_role_permissions(self):
        reg = Registry()

        def inspect_op(path: str = ".", online: bool = False) -> Result:
            return Result(status="ok", summary=f"inspected {path}", data={"online": online})

        def ship_op(path: str = ".", apply: bool = False) -> Result:
            if not apply:
                return Result(status="pending", summary="preview", next=f"odoo-workbench ship {path} --apply")
            return Result(status="ok", summary="shipped")

        reg.register(
            Operation(
                name="inspect_demo",
                handler=inspect_op,
                effect=Effect.READ,
                panel="Diario",
                mcp=True,
                local_only=("online",),
            )
        )
        reg.register(
            Operation(
                name="ship_demo",
                handler=ship_op,
                effect=Effect.RELEASE,
                panel="Entrega",
                mcp=False,
            )
        )

        # Readonly channel (MCP/Panel): READ ok, local_only blocked, RELEASE blocked
        res = dispatch(reg, "inspect_demo", {"path": "."}, readonly=True)
        self.assertEqual(res.status, "ok")
        self.assertEqual(res.exit_code, Exit.OK)
        with self.assertRaises(PermissionError):
            dispatch(reg, "inspect_demo", {"path": ".", "online": True}, readonly=True)
        with self.assertRaises(PermissionError):
            dispatch(reg, "ship_demo", {"path": ".", "apply": False}, readonly=True)

        # Local channel with reader role: preview (apply=False) allowed, real apply=True DENIED
        with patch.dict(os.environ, {"ODOO_WORKBENCH_ROLE": "reader"}, clear=False):
            prev = dispatch(reg, "ship_demo", {"path": ".", "apply": False}, readonly=False)
            self.assertEqual(prev.status, "pending")
            self.assertEqual(prev.exit_code, Exit.OK)
            with self.assertRaises(PermissionError):
                dispatch(reg, "ship_demo", {"path": ".", "apply": True}, readonly=False)

        # Local channel with developer role: apply=True allowed
        with patch.dict(os.environ, {"ODOO_WORKBENCH_ROLE": "developer"}, clear=False):
            done = dispatch(reg, "ship_demo", {"path": ".", "apply": True}, readonly=False)
            self.assertEqual(done.status, "ok")
            self.assertEqual(done.exit_code, Exit.OK)

    def test_result_serialization_and_exit_code_mapping(self):
        finding = Finding(rule="sec.sql", severity="error", file="models/a.py", line=12, message="SQL concat")
        blocked = Result(
            status="blocked",
            summary="1 bloqueo",
            findings=[finding],
            not_run=["pruebas Docker"],
            next="odoo-workbench check .",
        )
        self.assertEqual(blocked.exit_code, Exit.BLOCKED)
        as_dict = blocked.to_dict()
        self.assertEqual(as_dict["exit_code"], 1)
        self.assertEqual(as_dict["findings"][0]["rule"], "sec.sql")
        self.assertEqual(as_dict["not_run"], ["pruebas Docker"])

        self.assertEqual(exit_code_for_exception(PermissionError("no")), Exit.DENIED)
        self.assertEqual(exit_code_for_exception(ValueError("bad")), Exit.USAGE)
        self.assertEqual(exit_code_for_exception(FileNotFoundError("missing")), Exit.ENVIRONMENT)

        # ParamSpec sanity
        spec = ParamSpec(name="path", kind="argument", help="Carpeta del proyecto.")
        self.assertEqual(spec.kind, "argument")


if __name__ == "__main__":
    unittest.main()
