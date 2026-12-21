#!/usr/bin/env python3
"""
audit_bootstrap.py — scan an Odoo module for Bootstrap/CSS standard violations.

Usage:
    python3 audit_bootstrap.py path/to/module
    python3 audit_bootstrap.py path/to/addons --recursive
    python3 audit_bootstrap.py mod_a mod_b mod_c

Exits 1 if any ERROR-severity finding exists (safe for pre-commit / CI).
Exits 0 otherwise (WARN findings do not fail the build).
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SCANNED_EXTENSIONS = {".xml", ".js", ".scss", ".css"}
STYLE_EXTENSIONS = {".scss", ".css"}
MARKUP_EXTENSIONS = {".xml"}
SCRIPT_EXTENSIONS = {".js"}


@dataclass
class Finding:
    path: Path
    line: int
    code: str
    severity: str
    message: str

    def format(self) -> str:
        return f"{self.path}:{self.line}: {self.severity}: [{self.code}] {self.message}"


def _iter_module_roots(paths: list[Path], recursive: bool) -> list[Path]:
    """Resolve input paths to module roots (folders containing __manifest__.py)."""
    roots: list[Path] = []
    for p in paths:
        if not p.exists():
            continue
        if (p / "__manifest__.py").is_file():
            roots.append(p)
        elif recursive:
            for manifest in sorted(p.glob("*/__manifest__.py")):
                roots.append(manifest.parent)
        else:
            # Not a module root and not recursive — treat as a module anyway
            # (e.g. scanning a bare static/ tree during development).
            roots.append(p)
    return roots


def _iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in SCANNED_EXTENSIONS:
            yield path


# ── Pattern checks ──────────────────────────────────────────────────────────

_BS4_DATA_ATTR = re.compile(r'(?<!-bs)\bdata-(toggle|target|dismiss|parent|ride|slide)=')
_COL_XS = re.compile(r'\bcol-xs-\d+\b')
_DIRECTIONAL = re.compile(r'\b(ml|mr|pl|pr)-(0|1|2|3|4|5|auto)\b|\btext-(left|right)\b|\bfloat-(left|right)\b')
_INLINE_STYLE = re.compile(r'\b(style|t-attf-style|t-att-style)\s*=\s*"')
_IMPORTANT = re.compile(r'!important')
_ID_SELECTOR = re.compile(r'^\s*#[A-Za-z_][\w-]*\s*\{')
_HEX_OR_RGB = re.compile(r'#[0-9a-fA-F]{3,8}\b|rgba?\(')
_VAR_DECL_LINE = re.compile(r'^\s*(\$|--)[\w-]+\s*:')
_REIMPORT_BOOTSTRAP = re.compile(r'@import\s+["\']([^"\']*bootstrap[^"\']*)["\']|<link[^>]*bootstrap[^>]*\.css', re.IGNORECASE)
_ASSETS_COMMON = re.compile(r'web\.assets_common\b')
_JQUERY = re.compile(r'\$\(|jQuery\(')
_MANUAL_BS_JS = re.compile(r'new\s+bootstrap\.\w+\(|\.\b(modal|tooltip|popover|dropdown|collapse)\(\s*[\'"]?(show|hide|toggle)?')
_BADGE_BS4 = re.compile(r'\bbadge-(primary|secondary|success|danger|warning|info|light|dark)\b')
_FORM_GROUP = re.compile(r'\bform-group\b')
_CLOSE_BTN = re.compile(r'class\s*=\s*"[^"]*\bclose\b[^"]*"')
_CSS_VAR = re.compile(r'var\(\s*--')
_CLASS_SELECTOR = re.compile(r'^\s*\.([A-Za-z_][\w-]*)')


def _is_report_path(path: Path) -> bool:
    parts = {p.lower() for p in path.parts}
    return "reports" in parts or "report" in parts


def check_file(path: Path, module_name: str, odoo_version: int) -> list[Finding]:
    findings: list[Finding] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings
    lines = text.splitlines()
    ext = path.suffix
    is_style = ext in STYLE_EXTENSIONS
    is_markup = ext in MARKUP_EXTENSIONS
    is_script = ext in SCRIPT_EXTENSIONS
    in_report = _is_report_path(path)

    for i, line in enumerate(lines, start=1):
        if is_markup or is_script:
            if odoo_version >= 16 and not in_report and _BS4_DATA_ATTR.search(line):
                findings.append(Finding(path, i, "BS4-DATA-ATTR", "ERROR",
                    "BS4 data-* attribute silently no-ops in BS5 (e.g. data-toggle -> data-bs-toggle)."))
            if _COL_XS.search(line):
                findings.append(Finding(path, i, "BS3-COL-XS", "ERROR",
                    "BS3 col-xs-* leftover — use col-* (xs is the implicit default in BS4/5)."))
            if odoo_version >= 16 and not in_report and _BADGE_BS4.search(line):
                findings.append(Finding(path, i, "BADGE-BS4", "ERROR",
                    "BS4 badge-<color> removed in BS5 — check the bundled Bootstrap minor version before choosing bg-* or text-bg-*."))
            if odoo_version >= 16 and not in_report and _FORM_GROUP.search(line):
                findings.append(Finding(path, i, "FORM-GROUP-BS4", "WARN",
                    "BS4 .form-group removed in BS5 — use spacing utilities (e.g. mb-3) directly."))
            if odoo_version >= 16 and not in_report and _CLOSE_BTN.search(line):
                findings.append(Finding(path, i, "CLOSE-BTN-BS4", "WARN",
                    "BS4 .close dismiss button renamed to .btn-close in BS5."))

        if is_markup:
            if _INLINE_STYLE.search(line):
                findings.append(Finding(path, i, "INLINE-STYLE", "WARN",
                    "Review inline style in context: dynamic styles and PDF reports may require it."))

        if is_script:
            if _JQUERY.search(line):
                findings.append(Finding(path, i, "JQUERY-USAGE", "WARN",
                    "Check whether this is a legacy widget or OWL component before replacing jQuery."))
            if _MANUAL_BS_JS.search(line):
                findings.append(Finding(path, i, "MANUAL-BS-INSTANTIATION", "WARN",
                    "Manual Bootstrap component instantiation — use Odoo's Dialog/Popover services for correct OWL lifecycle cleanup."))

        if (is_markup or is_style or is_script) and _IMPORTANT.search(line):
            findings.append(Finding(path, i, "IMPORTANT-OVERRIDE", "WARN",
                "!important override — increase specificity with the module class prefix instead."))

        if (is_markup or is_style or is_script) and _ASSETS_COMMON.search(line):
            findings.append(Finding(path, i, "ASSETS-COMMON-INHERITED", "WARN",
                "web.assets_common inherited for new code — use web.assets_backend / web.assets_frontend."))

        if is_markup or is_style:
            reimport_match = _REIMPORT_BOOTSTRAP.search(line)
            if reimport_match:
                findings.append(Finding(path, i, "BOOTSTRAP-REIMPORTED", "ERROR",
                    "Bootstrap re-imported — already bundled by Odoo, doubles CSS weight and breaks dark mode cascade."))

        if is_style:
            if _ID_SELECTOR.search(line):
                findings.append(Finding(path, i, "ID-SELECTOR", "WARN",
                    "Id selector in SCSS — breaks with view inheritance/multi-instantiation, use a class."))

            if odoo_version >= 16 and not in_report and _DIRECTIONAL.search(line):
                findings.append(Finding(path, i, "RTL-DIRECTIONAL", "WARN",
                    "Directional class/property (ml-/mr-/text-left/...) breaks RTL — use logical equivalents (ms-/me-/text-start/...)."))

            if in_report and _CSS_VAR.search(line):
                findings.append(Finding(path, i, "CSS-VAR-IN-REPORT", "ERROR",
                    "CSS custom property in a report SCSS file — wkhtmltopdf does not resolve var(--...); use a compile-time SCSS variable."))

            if not in_report and _HEX_OR_RGB.search(line) and not _VAR_DECL_LINE.match(line):
                findings.append(Finding(path, i, "HARDCODED-COLOR", "WARN",
                    "Hardcoded color outside a variable declaration — use $o-* SCSS variables or --o-* custom properties."))

            class_match = _CLASS_SELECTOR.match(line)
            if class_match:
                cls = class_match.group(1)
                prefix = f"o_{module_name}"
                # Nested/contextual rules (start with a native Odoo class or '&') are fine.
                if not cls.startswith("o_") and not line.lstrip().startswith("&"):
                    findings.append(Finding(path, i, "MISSING-PREFIX", "WARN",
                        f"Top-level class '.{cls}' is not prefixed 'o_<module>_*' (expected something like '.{prefix}_*')."))
        else:
            # Directional classes also matter in markup (utility classes used directly)
            if is_markup and odoo_version >= 16 and not in_report and _DIRECTIONAL.search(line):
                findings.append(Finding(path, i, "RTL-DIRECTIONAL", "WARN",
                    "Directional class (ml-/mr-/text-left/...) breaks RTL — use logical equivalents (ms-/me-/text-start/...)."))

    return findings


def detect_version(root: Path, explicit: int | None = None) -> int:
    if explicit is not None:
        if explicit not in range(15, 20):
            raise ValueError("Supported Odoo series: 15–19")
        return explicit
    try:
        manifest = ast.literal_eval((root / "__manifest__.py").read_text())
        version = str(manifest.get("version", ""))
        match = re.fullmatch(r"(15|16|17|18|19)\.0(?:\.\d+)*", version)
        if match:
            return int(match[1])
    except (OSError, ValueError, SyntaxError, AttributeError):
        pass
    raise ValueError(f"{root}: cannot infer Odoo version; pass --odoo-version")


def audit_module(root: Path, odoo_version: int | None = None) -> list[Finding]:
    odoo_version = detect_version(root, odoo_version)
    module_name = root.name  # Odoo technical name, independent of the display name.
    findings: list[Finding] = []
    for path in _iter_files(root):
        findings.extend(check_file(path, module_name, odoo_version))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", help="Module directory/directories to audit")
    parser.add_argument("--recursive", action="store_true",
                         help="Treat each path as a container of modules (scans every */__manifest__.py found)")
    parser.add_argument("--odoo-version", type=int, choices=range(15, 20))
    args = parser.parse_args()

    roots = _iter_module_roots([Path(p) for p in args.paths], args.recursive)
    if not roots:
        print("No modules found to audit.", file=sys.stderr)
        return 1

    all_findings: list[Finding] = []
    for root in roots:
        try:
            all_findings.extend(audit_module(root, args.odoo_version))
        except ValueError as exc:
            parser.error(str(exc))

    all_findings.sort(key=lambda f: (str(f.path), f.line))

    errors = [f for f in all_findings if f.severity == "ERROR"]
    warnings = [f for f in all_findings if f.severity == "WARN"]

    for f in all_findings:
        print(f.format())

    print(f"\n{len(errors)} error(s), {len(warnings)} warning(s) across {len(roots)} module(s).")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
