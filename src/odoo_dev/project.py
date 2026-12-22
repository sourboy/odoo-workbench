"""Combine inventory, addon validation and defensive reviews."""
from collections import Counter
from pathlib import Path

from .addon_validation import validate_addon
from .guidance import major_version
from .security_review import security_review
from .test_discovery import inspect_tests
# Keep the original project imports available to callers.
from .inventory import MAX_FILE_BYTES, MODULE, SKIP, checkout_series, inspect_project, manifest, read_source


def review_project(root: Path, version: str) -> dict:
    return project_checks(root, version)[0]


def project_checks(root: Path, version: str, scan=None):
    """Return both the stable public report and detailed security findings."""
    target = f"{major_version(version)}.0"
    root = root.expanduser().resolve()
    if scan is None:
        scan = inspect_project(root, _review=True)
    findings = []
    def report(path, rule, message, severity="error"):
        findings.append(dict(file=path, rule=rule, message=message, severity=severity))
    if not scan["addon_count"]:
        report(".", "project.empty", "No readable addons in scope.")
    for issue in scan["problems"]:
        report(".", "project.incomplete", issue)
    for name in scan["duplicate_names"]:
        report(".", "project.duplicate", f"Ambiguous addon {name} in the selected tree.")
    for item in scan["checkout"]:
        if item["series"] != target:
            report(item["path"], "project.series", f"Checkout {item['series']} conflicts with {target}.")
    for addon in scan["addons"]:
        path = addon["path"]
        if not addon["installable"]:
            report(path, "manifest.disabled", "Addon is marked as not installable.")
        if addon["series_hint"] and addon["series_hint"] != target:
            report(path, "project.series", f"Manifest hint {addon['series_hint']} differs from {target}.")
        tests = inspect_tests(root / path)
        if tests["discovery"] != "imported":
            report(path, "tests.discovery", tests["discovery_label"] + ". Revisa tests/__init__.py y ejecuta las pruebas en Odoo.", "warning")
        result = validate_addon(root / path, target)
        for finding in result["findings"]:
            if finding["rule"] == "manifest.series" and addon["series_hint"]:
                continue
            findings.append({**finding, "file": (Path(path) / finding["file"]).as_posix()})
    security = security_review(root, target)
    existing = {(f["file"], f.get("line"), f["rule"]) for f in findings}
    for row in security["findings"]:
        if (row["file"], row["line"], row["rule"]) not in existing:
            findings.append(row)
    counts = Counter(f["severity"] for f in findings)
    report_data = {"scope": "static", "series": target, "ok": not counts["error"],
            "addons_checked": scan["addon_count"], "errors": counts["error"], "warnings": counts["warning"],
            "findings": findings, "security": {k: v for k, v in security.items() if k != "findings"}, "dependencies_outside_scan": scan["dependencies_outside_scan"],
            "runtime_validation": "not-run", "release_status": "requires_project_validation"}
    return report_data, security
