"""Keep the Python engine independent from the CLI framework, MCP SDK and circular imports."""
import ast
from graphlib import TopologicalSorter
from pathlib import Path
import unittest


def _module_name(package: Path, file: Path) -> str:
    rel = file.relative_to(package).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(["odoo_dev", *parts])


def _resolve_relative(current_mod: str, is_pkg: bool, level: int, module: str | None) -> str:
    parts = current_mod.split(".")
    base = parts if is_pkg else parts[:-1]
    parent = base[: len(base) - (level - 1)]
    if module:
        return ".".join([*parent, *module.split(".")])
    return ".".join(parent)


class ImportBoundaries(unittest.TestCase):
    def test_internal_imports_form_a_directed_acyclic_graph(self):
        package = Path(__file__).resolve().parents[1] / "src/odoo_dev"
        if not package.is_dir():
            self.skipTest("Source checkout required for architecture checks")
        files = [
            f
            for f in package.rglob("*.py")
            if "__pycache__" not in f.parts
            and "guard_files" not in f.parts
            and "panel_files" not in f.parts
        ]
        modules = {_module_name(package, f): f for f in files}
        graph: dict[str, set[str]] = {}
        for mod, path in modules.items():
            is_pkg = path.name == "__init__.py"
            is_cli_layer = mod == "odoo_dev.cli" or mod.startswith("odoo_dev.cli.") or mod in {
                "odoo_dev.cli_help",
                "odoo_dev.console",
            }
            tree = ast.parse(path.read_text(encoding="utf-8"))
            dependencies: set[str] = set()
            for node in ast.walk(tree):
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                if isinstance(node, ast.ImportFrom) and node.level:
                    base = _resolve_relative(mod, is_pkg, node.level, node.module)
                    targets = [base] if node.module else [f"{base}.{a.name}" for a in node.names]
                else:
                    targets = [node.module] if isinstance(node, ast.ImportFrom) and node.module else [
                        a.name for a in node.names
                    ]
                    for target in targets:
                        top = target.split(".")[0]
                        self.assertNotIn(top, {"mcp", "odoo_skills_mcp"}, f"{mod} must not import {top}")
                        if not is_cli_layer:
                            self.assertNotIn(
                                top,
                                {"typer", "click", "rich"},
                                f"Engine module {mod} must stay independent from CLI library '{top}'",
                            )
                for target in targets:
                    if target in modules and target != mod:
                        dependencies.add(target)
                    else:
                        parent = target.rsplit(".", 1)[0]
                        if parent in modules and parent != mod:
                            dependencies.add(parent)
            graph[mod] = dependencies
        self.assertEqual(set(TopologicalSorter(graph).static_order()), set(modules))
