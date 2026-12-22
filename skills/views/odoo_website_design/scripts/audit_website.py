#!/usr/bin/env python3
"""
audit_website.py — static design, accessibility and privacy audit for Odoo websites.

Scans website addons or themes (QWeb XML and SCSS/CSS) and saved HTML pages for the
rules of the odoo-website-design skill: palette contrast, keyboard focus, image alt
text, heading order, colors hard-coded in markup, external resources and unsafe links.

Usage:
    python3 audit_website.py path/to/website_addon
    python3 audit_website.py saved_page.html
    python3 audit_website.py path/to/addons --json

Exits 1 when an ERROR finding exists, 0 otherwise. Heuristic: it does not render the
page, run Odoo or replace a test with users.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import colorsys
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

MARKUP_SUFFIXES = {".xml", ".html", ".htm"}
STYLE_SUFFIXES = {".scss", ".css"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", "lib", "tests", ".secrets"}
HEADING = re.compile(r"^h([1-6])$")
HEX_IN_STYLE = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")
EXTERNAL = re.compile(r"^(https?:)?//", re.IGNORECASE)
PALETTE_ENTRY = re.compile(r"""['"](o-color-[1-5])['"]\s*:\s*(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)\b""")
OUTLINE_REMOVED = re.compile(r"outline\s*:\s*(none|0)\b", re.IGNORECASE)
EXTERNAL_IMPORT = re.compile(r"""@import\s+(url\()?\s*['"]?(https?:)?//""", re.IGNORECASE)
WIDE_GUTTER = re.compile(r"(?:^|\s)g(?:x)?-5(?:\s|$)")
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
MOTION = re.compile(r"@keyframes|\banimation\s*:|\banimation-name\s*:", re.IGNORECASE)


@dataclass
class Finding:
    path: str
    line: int
    code: str
    severity: str
    message: str

    def format(self) -> str:
        return f"{self.path}:{self.line}: {self.severity}: [{self.code}] {self.message}"


def luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    channels = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


class _MarkupAudit(HTMLParser):
    """Collect accessibility and privacy issues from QWeb or HTML markup."""

    def __init__(self, path: str, findings: list[Finding]):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.findings = findings
        self.last_heading = 0
        self.stack: list[tuple[str, str]] = []  # open (tag, class) pairs

    def add(self, code: str, severity: str, message: str) -> None:
        self.findings.append(Finding(self.path, self.getpos()[0], code, severity, message))

    def handle_startendtag(self, tag, attrs):
        self._check(tag, attrs)

    def handle_starttag(self, tag, attrs):
        self._check(tag, attrs)
        if tag not in VOID_TAGS:
            self.stack.append((tag, dict(attrs).get("class") or ""))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def _check(self, tag, attrs):
        attr = {k.lower(): (v or "") for k, v in attrs}
        names = set(attr)
        if tag == "template":
            self.last_heading = 0  # each QWeb template is its own page or fragment
        raw = self.get_starttag_text() or ""
        if tag == "img" and raw.startswith("<img") and not ({"alt", "t-att-alt", "t-attf-alt"} & names):
            self.add("img-alt", "WARN", "Imagen sin alt. Describe la imagen o usa alt=\"\" si es decorativa.")
        style = attr.get("style", "")
        if HEX_IN_STYLE.search(style):
            self.add("inline-color", "WARN", "Color fijo en style. Usa o_cc o_ccN, bg-o-color-N o text-o-color-N.")
        if any(k.startswith("on") and k[2:].isalpha() for k in names):
            self.add("inline-handler", "WARN", "Manejador JS inline (on*). Rompe una CSP estricta; usa un componente o interacción registrada.")
        if attr.get("target") == "_blank" and "noopener" not in attr.get("rel", "") and "noreferrer" not in attr.get("rel", ""):
            self.add("blank-rel", "INFO", "target=\"_blank\" sin rel: los navegadores actuales ya aplican noopener; "
                                          "añade rel=\"noopener noreferrer\" si no quieres enviar Referer.")
        tabindex = attr.get("tabindex", "")
        if tabindex.lstrip("-").isdigit() and int(tabindex) > 0:
            self.add("tabindex", "WARN", "tabindex positivo altera el orden del teclado.")
        for key in ("src", "href"):
            value = attr.get(key, "")
            if tag in ("script", "link", "iframe") and EXTERNAL.match(value):
                self.add("external-resource", "WARN",
                         f"<{tag}> carga {value[:60]} desde fuera: revisa privacidad, CSP y rendimiento.")
        classes = attr.get("class", "")
        if "row" in classes.split() and WIDE_GUTTER.search(classes):
            self.add("gutter-overflow", "WARN", "row con g-5/gx-5 sin punto de corte: supera el padding del contenedor "
                                                 "(15 px) y crea scroll horizontal en móvil. Usa g-4 g-lg-5.")
        if tag == "table" and not any("table-responsive" in classes for _, classes in self.stack):
            self.add("table-overflow", "WARN", "Tabla sin contenedor .table-responsive: en móvil desborda la página.")
        heading = HEADING.match(tag)
        if heading:
            level = int(heading.group(1))
            if self.last_heading and level > self.last_heading + 1:
                self.add("heading-skip", "WARN", f"Salto de h{self.last_heading} a h{level}: no saltes niveles.")
            self.last_heading = level


def audit_markup(path: Path, label: str) -> list[Finding]:
    findings: list[Finding] = []
    parser = _MarkupAudit(label, findings)
    try:
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
        parser.close()
    except Exception as exc:  # malformed markup should not stop the audit
        findings.append(Finding(label, 1, "parse", "WARN", f"No se pudo analizar: {exc}"))
    return findings


def audit_style(path: Path, label: str) -> tuple[list[Finding], list[tuple[int, dict[str, str]]], bool, bool]:
    findings: list[Finding] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    palettes: list[tuple[int, dict[str, str]]] = []  # (first line, colors) per palette, in file order
    editor_only = "edit" in path.name  # Website Builder styles, not the public page
    for number, line in enumerate(text.splitlines(), start=1):
        if OUTLINE_REMOVED.search(line) and "focus-visible" not in text:
            findings.append(Finding(label, number, "focus-removed", "WARN" if editor_only else "ERROR",
                                    "Se quita el contorno de foco sin alternativa :focus-visible."))
        if EXTERNAL_IMPORT.search(line):
            findings.append(Finding(label, number, "external-import", "WARN",
                                    "@import externo: descarga en cada visita y depende de un tercero."))
        for key, color in PALETTE_ENTRY.findall(line):
            if not palettes or key in palettes[-1][1]:
                palettes.append((number, {}))
            palettes[-1][1][key] = color
    has_motion = bool(MOTION.search(text))
    reduced = "prefers-reduced-motion" in text
    return findings, palettes, has_motion, reduced


def _rgb(hex_color: str) -> tuple[float, float, float]:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def odoo_link_color(link: str, background: str) -> str:
    """Mirror Odoo's auto-contrast/increase-contrast (17-19): step HSL lightness by 1 %
    (25 steps max) until the summed RGB channel difference reaches 500. Not a WCAG rule."""
    color, bg = _rgb(link), _rgb(background)
    hue, light, sat = colorsys.rgb_to_hls(*(c / 255 for c in color))
    step = -0.01 if luminance(link) < luminance(background) else 0.01
    for _ in range(25):
        if not 0.001 < light < 0.999 or sum(abs(a - b) for a, b in zip(color, bg)) >= 500:
            break
        light += step
        color = tuple(c * 255 for c in colorsys.hls_to_rgb(hue, light, sat))
    return "#%02X%02X%02X" % tuple(round(c) for c in color)


def audit_palette(palette: dict[str, str], label: str, line: int = 1) -> list[Finding]:
    """Check the contrast Odoo's color combinations rely on (o_cc1, o_cc2, o_cc4)."""
    findings = []

    def add(ratio, minimum, what):
        if ratio < minimum:
            findings.append(Finding(label, line, "palette-contrast", "ERROR" if ratio < 3.0 else "WARN",
                                    f"{what}: {ratio}:1, mínimo {minimum}:1."))

    for bg, combo in (("o-color-4", "o_cc1"), ("o-color-3", "o_cc2")):
        if "o-color-1" in palette and bg in palette:
            shown = odoo_link_color(palette["o-color-1"], palette[bg])
            add(contrast(shown, palette[bg]), 4.5, f"Enlaces de {combo} ({shown} tras el ajuste automático de Odoo) sobre {bg}")
            if combo == "o_cc1" and shown.upper() != palette["o-color-1"].upper():
                findings.append(Finding(label, line, "link-shift", "INFO",
                                        f"Odoo pintará los enlaces de {combo} en {shown}, no en {palette['o-color-1']}. "
                                        "Si importa el tono de marca, ajusta o-color-1."))
    if "o-color-5" in palette and "o-color-3" in palette:
        add(contrast(palette["o-color-5"], palette["o-color-3"]), 4.5, "Títulos de o_cc2 (o-color-5) sobre su fondo (o-color-3)")
    if "o-color-1" in palette and "o-color-5" in palette:
        add(contrast(palette["o-color-1"], palette["o-color-5"]), 3.0, "Botón primario de o_cc4 (o-color-5) sobre su fondo (o-color-1)")
    return findings


def iter_files(root: Path):
    if root.is_file():
        yield root
        return
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        if SKIP_DIRS & set(path.relative_to(root).parts[:-1]):
            continue
        if path.suffix.lower() in MARKUP_SUFFIXES | STYLE_SUFFIXES:
            yield path


def audit(paths: list[Path]) -> dict:
    findings: list[Finding] = []
    scanned = 0
    for root in paths:
        if not root.exists():
            findings.append(Finding(str(root), 0, "missing", "ERROR", "Ruta inexistente."))
            continue
        base = root if root.is_dir() else root.parent
        palettes: list[tuple[str, int, dict[str, str]]] = []
        motion_files: list[str] = []
        reduced_anywhere = False
        for path in iter_files(root):
            scanned += 1
            label = path.relative_to(base).as_posix()
            if path.suffix.lower() in MARKUP_SUFFIXES:
                findings.extend(audit_markup(path, label))
            else:
                style_findings, found, has_motion, reduced = audit_style(path, label)
                findings.extend(style_findings)
                palettes.extend((label, line, colors) for line, colors in found if len(colors) >= 2)
                if has_motion:
                    motion_files.append(label)
                reduced_anywhere = reduced_anywhere or reduced
        for label, line, palette in palettes:
            findings.extend(audit_palette(palette, label, line))
        if motion_files and not reduced_anywhere:
            findings.append(Finding(motion_files[0], 1, "reduced-motion", "WARN",
                                    "Hay animaciones sin @media (prefers-reduced-motion: reduce)."))
    errors = sum(f.severity == "ERROR" for f in findings)
    return {
        "ok": errors == 0,
        "scanned_files": scanned,
        "errors": errors,
        "warnings": sum(f.severity == "WARN" for f in findings),
        "infos": sum(f.severity == "INFO" for f in findings),
        "findings": [asdict(f) for f in findings],
        "scope": "static-heuristic: no rendering, no Odoo runtime, no user testing",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", type=Path, help="Addon, tema, carpeta de addons o página .html guardada")
    parser.add_argument("--json", action="store_true", help="Salida JSON")
    parser.add_argument("--no-info", action="store_true", help="Oculta hallazgos INFO")
    args = parser.parse_args(argv)
    result = audit(args.paths)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for row in result["findings"]:
            if not (args.no_info and row["severity"] == "INFO"):
                print(Finding(**row).format())
        print(f"{result['scanned_files']} archivos · {result['errors']} errores · {result['warnings']} avisos · {result['infos']} notas · {result['scope']}")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
