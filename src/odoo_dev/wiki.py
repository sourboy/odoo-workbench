"""Opt-in, project-local case notes. Never execute content or promote it into the catalog."""
from datetime import date
import json
from pathlib import Path
import re

from .guidance import major_version, normalize
from .inventory import read_source

SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
CASE = re.compile(rf"case-(\d{{2}})-({SLUG})")
REVISION = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
MAX_BYTES = 65536
MAX_CASES = 500


def case_template(title, version):
    """One schema for local notes and the read-only MCP operation."""
    return {
        "title": title, "odoo_version": f"{major_version(version)}.0", "status": "draft",
        "edition_and_dependencies": [], "source_commit": "", "problem": "",
        "reproduction": "", "rows_total_and_touched": "", "permissions_and_companies": "",
        "native_options_considered": [], "solution": "", "override_justification": "",
        "counterexample": "", "failing_test": "", "measurement_before_after": {},
        "tests_and_results": [], "limitations": [], "sources": [], "reviewed_on": "", "related": [],
        "promotion": "Conservar la ficha fuera del repositorio. Publicar solo una reproducción ficticia revisada, sin identificadores internos, credenciales ni datos de clientes.",
    }


def _title_ok(title):
    return isinstance(title, str) and title.isprintable() and bool(title.strip()) and len(title) <= 160


def new_case(folder, slug, title, version, *, dry_run=False):
    if not re.fullmatch(SLUG, slug) or len(slug) > 64 or not _title_ok(title):
        raise ValueError("Usa un identificador corto en minúsculas con guiones y un título de hasta 160 caracteres.")
    data = case_template(title.strip(), version)
    if folder.is_symlink():
        raise ValueError("Selecciona una carpeta directa para los casos.")
    path = folder / f"case-{major_version(version)}-{slug}.json"
    if dry_run:
        if path.exists() or path.is_symlink():
            raise ValueError("El caso ya existe.")
        return {"ok": True, "path": str(path), "status": "would_create"}
    folder.mkdir(mode=0o700, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    except FileExistsError as exc:
        raise ValueError("El caso ya existe. Revisa el archivo antes de editarlo.") from exc
    return {"ok": True, "path": str(path), "status": "draft"}


def _read_case(path):
    match = CASE.fullmatch(path.stem)
    if not match or len(match[2]) > 64 or path.is_symlink() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Nombre, enlace o tamaño de caso inválido.")
    series = major_version(match[1])
    try:
        row = json.loads(read_source(path))
    except (ValueError, RecursionError) as exc:
        raise ValueError("JSON inválido.") from exc
    if not isinstance(row, dict) or row.get("odoo_version") != f"{series}.0" or not _title_ok(row.get("title")):
        raise ValueError("Falta el título o la serie difiere del nombre del archivo.")
    if row.get("status") not in ("draft", "validated", "deprecated"):
        raise ValueError("Estado inválido.")
    links = row.get("related", [])
    if not isinstance(links, list) or any(not isinstance(link, str) or not CASE.fullmatch(link)
                                         or link == path.stem for link in links):
        raise ValueError("related requiere identificadores de otros casos sin extensión.")
    if row["status"] == "validated":
        for key in ("problem", "reproduction", "solution", "permissions_and_companies", "counterexample", "failing_test"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"Completa {key} antes de declarar el caso validado.")
        for key in ("edition_and_dependencies", "native_options_considered", "sources", "tests_and_results", "limitations"):
            if not isinstance(row.get(key), list) or not row[key] or not all(
                    isinstance(value, str) and value.strip() for value in row[key]):
                raise ValueError(f"Completa la lista {key} con evidencia legible.")
        if not isinstance(row.get("source_commit"), str) or not REVISION.fullmatch(row["source_commit"]):
            raise ValueError("Indica el commit íntegro o SHA-256 de la fuente revisada.")
        try:
            reviewed = date.fromisoformat(row.get("reviewed_on", ""))
            if reviewed.isoformat() != row["reviewed_on"]:
                raise ValueError
        except (TypeError, ValueError) as exc:
            raise ValueError("Usa AAAA-MM-DD en reviewed_on.") from exc
        if reviewed > date.today():
            raise ValueError("La revisión no puede ser futura.")
    return row


def _label(title):
    # Escape user-supplied text in generated Markdown, including HTML and links.
    return re.sub(r'([\\`*_{}\[\]()<>!&|~])', r'\\\1', title)


def catalog(folder, mode, *, version="", query="", commit=""):
    """Build a bounded index on demand. Return metadata only, never full notes."""
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Indica una carpeta de casos existente sin enlaces.")
    series = f"{major_version(version)}.0" if mode == "search" else ""
    if commit and not REVISION.fullmatch(commit):
        raise ValueError("Usa el commit completo o SHA-256.")
    rows, errors = {}, []
    for path in folder.iterdir():
        if path.suffix != ".json":
            continue
        if len(rows) + len(errors) >= MAX_CASES:
            raise ValueError("Divide el índice en carpetas de hasta 500 casos.")
        try:
            rows[path.stem] = _read_case(path)
        except (OSError, ValueError) as exc:
            errors.append(f"{path.name} · {exc}")
    for name, row in rows.items():
        for link in row.get("related", []):
            if link not in rows:
                errors.append(f"{name} · Referencia ausente · {link}")
    if errors:
        return {"ok": False, "errors": sorted(errors)[:12], "error_count": len(errors)}
    if mode == "check":
        return {"ok": True, "cases": len(rows), "validation": "structure-only",
                "drafts": sum(row["status"] == "draft" for row in rows.values())}
    if mode == "index":
        entries = [f"- [{_label(row['title'])}]({name}.json) · {row['odoo_version']} · {row['status']}"
                   for name, row in sorted(rows.items())]
        return {"ok": True, "markdown": "\n".join(["# Casos de Odoo", "", *entries])}
    terms = normalize(query).split()
    matches = []
    for name, row in rows.items():
        if row["status"] != "validated" or row["odoo_version"] != series:
            continue
        if commit and row["source_commit"] != commit:
            continue
        searchable = normalize(" ".join([name, row["title"], row["problem"], row["solution"], *row["edition_and_dependencies"]]))
        if all(term in searchable for term in terms):
            matches.append({"file": name + ".json", **{k: row[k] for k in ("title", "reviewed_on", "source_commit")}})
    matches.sort(key=lambda m: (m["reviewed_on"], m["file"]), reverse=True)
    return {"ok": True, "series": series, "matched": len(matches), "results": matches[:5],
            "scope": "Estado declarado por el autor. Contrasta la revisión, el contexto y la prueba antes de reutilizar."}


def configure(command):
    actions = command.add_subparsers(dest="mode", required=True)
    for mode, description in (("new", "Crear un borrador sin sobrescribir."), ("check", "Revisar estructura y enlaces."),
                              ("index", "Mostrar índice Markdown."), ("search", "Buscar antecedentes en una serie.")):
        sub = actions.add_parser(mode, help=description, description=description)
        sub.add_argument("directory", type=Path)
        if mode in ("new", "search"):
            sub.add_argument("-v", "--odoo-version", required=True)
        if mode == "new":
            sub.add_argument("--id", required=True)
            sub.add_argument("--title", required=True)
        if mode == "search":
            sub.add_argument("--query", required=True)
            sub.add_argument("--commit", default="")


def execute(args):
    if args.mode == "new":
        return new_case(args.directory, args.id, args.title, args.odoo_version, dry_run=args.dry_run)
    if args.mode == "search":
        return catalog(args.directory, args.mode, version=args.odoo_version, query=args.query, commit=args.commit)
    data = catalog(args.directory, args.mode)
    if args.mode == "index" and not args.json and data["ok"]:
        return data["markdown"]
    return data
