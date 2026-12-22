"""Terminal reader for the same Markdown manual distributed with the project."""
from pathlib import Path
import re

from .console import Screen
from .guidance import normalize

ALIASES = {
    "kiro": "usar odoo dev", "agentes": "usar odoo dev", "skills": "usar odoo dev",
    "formatos": "primera consulta", "toon": "primera consulta", "compact": "primera consulta",
    "inicio": "primera consulta", "tui": "primera consulta", "ia": "usar odoo dev", "mcp": "usar odoo dev",
    "fuentes": "instalar", "instalacion": "instalar", "plan": "planificar",
    "modulos": "crear un modulo", "vistas": "interfaz", "ux": "interfaz", "widgets": "interfaz",
    "debug": "diagnostico", "bigdata": "diagnostico", "clickhouse": "diagnostico",
    "seguridad": "revisar antes", "analisis": "revisar antes", "check": "revisar antes", "panel": "revisar antes",
    "ship": "empaquetar", "export": "empaquetar", "produccion": "empaquetar", "despliegue": "empaquetar", "docker": "empaquetar",
    "obsidian": "documentar", "actualizacion": "actualizar", "errores": "resolver problemas",
}


def chapters():
    path = Path(__file__).with_name("manual-de-uso.md")
    if not path.is_file():
        path = Path(__file__).resolve().parents[2] / "docs" / path.name
    sections = []
    in_code = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
        if not in_code and line.startswith("## "):
            sections.append((line[3:], []))
        elif sections:
            sections[-1][1].append(line)
    return [{"number": i, "title": title, "body": "\n".join(lines).strip()}
            for i, (title, lines) in enumerate(sections, 1)]


def lookup(words):
    chapters_list = chapters()
    query = normalize(" ".join(words).strip())
    key = ALIASES.get(query, query)
    if not query:
        items = chapters_list
    elif query in ("todo", "all"):
        return {"chapters": chapters_list, "index": False}
    elif query.isdecimal():
        items = [c for c in chapters_list if str(c["number"]) == query.lstrip("0")]
    else:
        items = [c for c in chapters_list if key in normalize(c["title"])]
        if not items:
            items = [c for c in chapters_list if query in normalize(c["body"])]
    if not items:
        raise ValueError("Sin coincidencias. Usa odoo-dev docs para consultar el índice.")
    index = not query or len(items) > 1
    if index:
        items = [{k: c[k] for k in ("number", "title")} for c in items]
    return {"chapters": items, "index": index}


def _inline(line):
    return re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line).replace("**", "").replace("`", "")


def _render_chapter(ui, body):
    code = False
    paragraph = []
    def flush():
        if paragraph:
            ui.line(_inline(" ".join(paragraph)))
            paragraph.clear()

    for line in body.splitlines():
        if line.startswith("```"):
            flush()
            code = not code
        elif code:
            # Preserve indentation and shell continuations when copied from the terminal.
            ui.rows.append(ui.ink(line, "1;36"))
        elif not line:
            flush()
            if ui.rows[-1]:
                ui.line()
        elif line.startswith("### "):
            flush()
            ui.line(_inline(line[4:]), color="1;35")
        elif line.startswith("!["):
            flush()
            ui.line("Imagen en el manual web · " + _inline(line[1:]))
        elif line.startswith("|"):
            flush()
            if not re.fullmatch(r"[ |:\-]+", line):
                label, *rest = line.strip("|").split("|")
                ui.pair(_inline(label.strip()), _inline(" · ".join(t.strip() for t in rest)))
        elif line.startswith("- ") or re.match(r"^\d+\. ", line):
            flush()
            paragraph.append(line)
        else:
            paragraph.append(line.removeprefix("> ").strip())
    flush()


def render(data):
    ui = Screen()
    ui.banner("Manual de uso")
    for item in data["chapters"]:
        number = f"{item['number']:02d}"
        if data["index"]:
            ui.pair(number, item["title"], 8)
        else:
            ui.heading(number + "   " + item["title"])
            ui.line()
            _render_chapter(ui, item["body"])
    if data["index"]:
        ui.heading("Abrir un capítulo")
        ui.line("odoo-dev docs 6     ·   por número")
        ui.line("odoo-dev docs vistas   ·   por tema")
        ui.line("odoo-dev docs todo | less   ·   manual completo")
    else:
        ui.heading("Volver al índice")
        ui.line("odoo-dev docs")
    return str(ui)
