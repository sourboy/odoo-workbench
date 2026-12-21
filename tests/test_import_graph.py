"""Keep the Python engine independent from the CLI, SDK and circular imports."""
import ast
from graphlib import TopologicalSorter
from pathlib import Path
import unittest


class ImportBoundaries(unittest.TestCase):
    def test_internal_imports_form_a_directed_acyclic_graph(self):
        package = Path(__file__).resolve().parents[1] / "src/odoo_dev"
        if not package.is_dir():
            self.skipTest("Source checkout required for architecture checks")
        paths = {f.stem: f for f in package.glob("*.py")}
        graph = {}
        for name, path in paths.items():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            dependencies = set()
            for node in ast.walk(tree):
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                if isinstance(node, ast.ImportFrom) and node.level:
                    targets = [node.module] if node.module else [a.name for a in node.names]
                else:
                    targets = [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                    self.assertFalse(any(t.split(".")[0] in {"mcp", "odoo_skills_mcp"} for t in targets), name)
                    targets = [t.removeprefix("odoo_dev.") for t in targets if t.startswith("odoo_dev.")]
                dependencies.update(t.split(".")[0] for t in targets)
            graph[name] = dependencies & paths.keys()
        self.assertEqual(set(TopologicalSorter(graph).static_order()), set(paths))
