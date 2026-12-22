"""Conservative evidence for direct Odoo imports. Never import project code."""
import ast

from .inventory import read_source

CASES = {"TransactionCase", "SavepointCase", "HttpCase", "SingleTransactionCase",
         "BaseCase", "BaseCommon", "TestCase"}


def _tree(file):
    try:
        return ast.parse(read_source(file)).body
    except (OSError, SyntaxError, ValueError, RecursionError):
        return None


def inspect_tests(addon_dir):
    folder = addon_dir / "tests"
    result = dict(test_files=0, test_classes=0, test_methods=0, discovery="absent",
                  discovery_label="Sin archivos", runtime_validation="not-run")
    if not folder.is_dir() or folder.is_symlink():
        return result
    init = _tree(folder / "__init__.py")
    imported = set()
    for node in init or ():
        if isinstance(node, ast.ImportFrom) and node.level == 1:
            if not node.module:
                imported.update(alias.name for alias in node.names)
            else:
                imported.add(node.module.split(".")[0])
    incomplete = init is None
    for file in sorted(folder.glob("test_*.py")):
        result["test_files"] += 1
        body = _tree(file)
        if body is None or file.stem not in imported:
            incomplete = True
        cases = set()
        methods = 0
        for node in body or ():
            if isinstance(node, ast.ImportFrom) and node.module in ("odoo.tests", "odoo.tests.common", "unittest"):
                cases.update(a.asname or a.name for a in node.names if a.name in CASES)
            if isinstance(node, ast.ClassDef) and any(isinstance(b, ast.Name) and b.id in cases for b in node.bases):
                count = sum(isinstance(f, ast.FunctionDef) and f.name.startswith("test_") for f in node.body)
                if count:
                    result["test_classes"] += 1
                    methods += count
        result["test_methods"] += methods
        incomplete |= not methods
    if result["test_files"]:
        if incomplete:
            result.update(discovery="pending", discovery_label="Descubrimiento pendiente")
        else:
            result.update(discovery="imported", discovery_label="Importación detectada")
    return result
