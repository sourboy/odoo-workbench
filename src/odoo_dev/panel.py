"""Read-only Owl 3 Visual Panel for Odoo Dev environments, DevOps topology, security & tests.

Strictly read-only ("mostrar, solo mostrar"):
- Never mutates project files, databases, containers, or configurations.
- Never reads secret values (.secrets/* or admin_passwd).
- Offline-first with strict CSP (scripts pinned by SHA-256, no 'unsafe-eval', no external CDNs).
- Local live server binds exclusively to loopback (127.0.0.1 / localhost / ::1), allows GET only
  and rejects foreign Host headers (DNS rebinding).

The UI runs on ``panel_files/owl3_runtime.js``: a small in-house runtime that follows the Owl 3
signal API (signal / computed / effect + a QWeb subset). It is not the official ``@odoo/owl``
build, whose template compiler needs ``new Function`` and therefore 'unsafe-eval'.
"""
from __future__ import annotations

import ast
import base64
from functools import lru_cache
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
from tempfile import NamedTemporaryFile
import webbrowser

from . import hub, workspace
from .inventory import inspect_project, read_source
from .maintain import maintain_i18n
from .odoo_graph import build_graph
from .project import review_project
from .project_profile import load_profile
from .risk import assess_risk
from .security_review import security_review
from .sources import series
from .style import style_review

ASSETS_DIR = Path(__file__).with_name("panel_files")
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
RISK_LABELS = {"low": "Bajo", "medium": "Medio", "high": "Alto", "critical": "Crítico"}


def _display_path(path: Path, base: Path | None = None) -> str:
    resolved = path.resolve()
    if base is not None and resolved.is_relative_to(base):
        rel = resolved.relative_to(base).as_posix()
        return rel or "."
    home = Path.home().resolve()
    if resolved.is_relative_to(home):
        rel_home = resolved.relative_to(home).as_posix()
        return f"~/{rel_home}" if rel_home else "~"
    return resolved.as_posix()


@lru_cache(maxsize=1)
def _load_ui_assets() -> tuple[str, str, str]:
    css = (ASSETS_DIR / "panel.css").read_text(encoding="utf-8")
    owl_js = (ASSETS_DIR / "owl3_runtime.js").read_text(encoding="utf-8")
    app_js = (ASSETS_DIR / "panel_app.js").read_text(encoding="utf-8")
    return css, owl_js, app_js


def _script_hash(source: str) -> str:
    digest = hashlib.sha256(source.encode("utf-8")).digest()
    return "'sha256-" + base64.b64encode(digest).decode("ascii") + "'"


def csp_policy() -> str:
    """CSP that only runs the two bundled scripts, pinned by their SHA-256 hashes."""
    _css, owl_js, app_js = _load_ui_assets()
    return (
        "default-src 'none'; style-src 'unsafe-inline'; "
        f"script-src {_script_hash(owl_js)} {_script_hash(app_js)}; "
        "img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'"
    )


def _count_test_metrics(addon_dir: Path) -> dict:
    tests_dir = addon_dir / "tests"
    if not tests_dir.is_dir() or tests_dir.is_symlink():
        return {"test_files": 0, "test_classes": 0, "test_methods": 0}
    files = 0
    classes = 0
    methods = 0
    for py in sorted(tests_dir.glob("test_*.py")):
        if py.is_symlink() or not py.is_file():
            continue
        files += 1
        try:
            tree = ast.parse(read_source(py))
        except (OSError, SyntaxError, ValueError):
            continue
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods_in_cls = sum(
                    1 for item in node.body
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_")
                )
                if methods_in_cls or any("Case" in ast.unparse(b) for b in node.bases if hasattr(ast, "unparse")):
                    classes += 1
                methods += methods_in_cls
    return {"test_files": files, "test_classes": classes, "test_methods": methods}


def _resolve_target_context(target: str | Path, odoo_version: str = "") -> dict:
    raw = Path(target or ".").expanduser()
    if raw.is_symlink() or not raw.exists():
        raise ValueError("Indica una carpeta local existente y sin enlaces simbólicos en la raíz.")
    root = raw.resolve()
    if not root.is_dir():
        raise ValueError("La ruta del panel debe ser un directorio.")

    # Case 1: Full Architect Hub root
    if (root / hub.HUB_MARKER).is_file() and not (root / hub.HUB_MARKER).is_symlink():
        info = hub.hub_status(root)
        projects = workspace.inventory(root / "projects")["projects"] if (root / "projects").is_dir() else []
        ver = series(odoo_version) if odoo_version else (
            projects[0]["series"] if projects else (sorted(info["core_series"])[-1] if info["core_series"] else "19.0")
        )
        scan_dirs = [
            root / f"catalog/shared-addons/{ver}",
            *(Path(p["root"]) / "addons/custom" for p in projects if p["series"] == ver),
        ]
        existing_scans = [d for d in scan_dirs if d.is_dir() and not d.is_symlink()]
        return {
            "kind": "hub",
            "root": root,
            "series": ver,
            "hub_info": info,
            "hub_projects": projects,
            "ws_info": None,
            "addons_dir": existing_scans[0] if existing_scans else (root / "projects"),
        }

    # Case 2: Initialized Workspace (Mono-environment or Hub-connected)
    if (root / workspace.MARKER).is_file():
        ws_info = workspace.check(root)
        ver = series(odoo_version) if odoo_version else ws_info["settings"]["series"]
        active = hub.active_hub()
        linked_hub = active if (
            active and (
                root.is_relative_to(active)
                or any(not Path(p).is_relative_to(root) and Path(p).is_relative_to(active)
                       for p in ws_info["addons_path"])
            )
        ) else None
        hub_projects = workspace.inventory(linked_hub / "projects")["projects"] if linked_hub else []
        return {
            "kind": "hub-project" if linked_hub else "mono-workspace",
            "root": root,
            "series": ver,
            "hub_info": hub.hub_status(linked_hub) if linked_hub else None,
            "hub_projects": hub_projects,
            "ws_info": ws_info,
            "addons_dir": root / "addons/custom",
        }

    # Case 3: Plain addons / module folder
    prof = load_profile(root)
    if odoo_version:
        ver = series(odoo_version)
    elif prof:
        ver = prof["series"]
    else:
        scan = inspect_project(root, _review=True)
        hints = [a["series_hint"] for a in scan["addons"] if a.get("series_hint")]
        ver = hints[0] if hints else "19.0"
    return {
        "kind": "addons-folder",
        "root": root,
        "series": ver,
        "hub_info": None,
        "hub_projects": [],
        "ws_info": None,
        "addons_dir": root,
    }


def _build_environment_section(ctx: dict) -> dict:
    root: Path = ctx["root"]
    kind = ctx["kind"]
    ws = ctx["ws_info"]

    if kind == "hub":
        kind_label = "Ambiente Completo Multi-Proyecto (Hub)"
        short_kind = "Ambiente Completo"
        mode_label = f"{len(ctx['hub_projects'])} proyectos aislados en projects/"
        folders = [
            {"path": "core/", "purpose": "Código fuente oficial de Odoo por serie", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "enterprise/<serie>/", "purpose": "Copias autorizadas de Odoo Enterprise", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "catalog/shared-addons/<serie>/", "purpose": "Módulos propios reutilizables entre clientes", "editable": True, "access_label": "CATÁLOGO PROPIO"},
            {"path": "catalog/oca/<serie>/", "purpose": "Caché local de repositorios OCA", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "knowledge/cases/", "purpose": "Casos técnicos verificados (odoo-dev wiki)", "editable": True, "access_label": "MEMORIA IA"},
            {"path": "projects/<cliente>/", "purpose": "Entornos aislados por cliente (puerto + BD propios)", "editable": True, "access_label": "PROYECTOS"},
        ]
        ai_docs = [
            {"file": "AMBIENTE.md", "role": "Mapa vivo del ecosistema completo (local)", "present": (root / "AMBIENTE.md").is_file()},
            {"file": "AGENTS.md", "role": "Reglas globales de aislamiento para agentes IA", "present": (root / "AGENTS.md").is_file()},
            {"file": "README.md", "role": "Guía operativa del Hub", "present": (root / "README.md").is_file()},
        ]
        addons_path = []
    elif ws is not None:
        s = ws["settings"]
        is_docker = s.get("mode") == "docker"
        kind_label = (
            "Proyecto conectado a Ambiente Completo (Hub)"
            if kind == "hub-project"
            else "Mono-ambiente independiente (proyecto separado)"
        )
        short_kind = "Proyecto en Hub" if kind == "hub-project" else "Mono-ambiente"
        mode_label = f"{'Docker Compose' if is_docker else 'Fuentes locales'} · HTTP 127.0.0.1:{s['port']} · {s['database']}"
        folders = [
            {"path": "addons/custom/", "purpose": "Código exclusivo de este proyecto", "editable": True, "access_label": "EDITABLE"},
            {"path": "addons/shared/", "purpose": "Módulos propios reutilizados en varios proyectos", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "addons/oca/", "purpose": "Repositorios comunitarios OCA", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "addons/third-party/", "purpose": "Addons externos de terceros", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "addons/enterprise/", "purpose": "Copia autorizada de Odoo Enterprise", "editable": False, "access_label": "SOLO LECTURA"},
            {"path": "docs/", "purpose": "Contexto funcional, arquitectura y requerimientos para humanos e IA", "editable": True, "access_label": "EDITABLE (GIT)"},
            {"path": ".secrets/" if is_docker else "config/local.conf", "purpose": "Credenciales locales privadas fuera de Git (nunca leídas por el panel)", "editable": False, "access_label": "PRIVADO 0700"},
        ]
        ai_docs = [
            {"file": "AMBIENTE.md", "role": "Mapa local vivo de carpetas, puertos y rutas (fuera de Git)", "present": (root / "AMBIENTE.md").is_file()},
            {"file": "AGENTS.md", "role": "Instrucciones universales para cualquier IA (versionable)", "present": (root / "AGENTS.md").is_file()},
            {"file": ".odoo-dev-project.json", "role": "Fija la serie Odoo automáticamente en la CLI", "present": (root / ".odoo-dev-project.json").is_file()},
            {"file": "docs/context.md", "role": "Reglas de negocio, país, multiempresa y volumetría", "present": (root / "docs/context.md").is_file()},
            {"file": "docs/architecture.md", "role": "Decisiones ADR, módulos e integraciones", "present": (root / "docs/architecture.md").is_file()},
            {"file": "docs/requirements.md", "role": "Requerimientos activos y criterios de aceptación", "present": (root / "docs/requirements.md").is_file()},
        ]
        addons_path = []
        for idx, raw_p in enumerate(ws["addons_path"], start=1):
            p = Path(raw_p)
            editable = p == root / "addons/custom"
            if editable:
                role = "EDITABLE · custom"
            elif p == root / "addons/shared" or (s.get("shared") and str(p) == s.get("shared")):
                role = "SOLO LECTURA · shared"
            elif p == root / "addons/enterprise" or (s.get("enterprise") and str(p) == s.get("enterprise")):
                role = "SOLO LECTURA · Enterprise"
            elif s.get("source") and p.is_relative_to(Path(s["source"])):
                role = "SOLO LECTURA · Odoo Core"
            else:
                role = "SOLO LECTURA · OCA / terceros"
            addons_path.append({
                "order": idx,
                "label": _display_path(p, root),
                "editable": editable,
                "role": role,
            })
    else:
        kind_label = "Carpeta directa de módulos Odoo"
        short_kind = "Carpeta Addons"
        mode_label = f"Inspección estática · Odoo {ctx['series']}"
        folders = [
            {"path": ".", "purpose": "Árbol de módulos inspeccionado en solo lectura", "editable": True, "access_label": "CÓDIGO"},
        ]
        ai_docs = [
            {"file": "AGENTS.md", "role": "Instrucciones para agentes de IA", "present": (root / "AGENTS.md").is_file()},
            {"file": ".odoo-dev-project.json", "role": "Perfil portátil de serie y flujo", "present": (root / ".odoo-dev-project.json").is_file()},
        ]
        addons_path = []

    return {
        "kind": kind,
        "kind_label": kind_label,
        "short_kind": short_kind,
        "mode_label": mode_label,
        "root_label": _display_path(root),
        "folders": folders,
        "ai_docs": ai_docs,
        "addons_path": addons_path,
        "hub_projects": [
            {
                "name": p["name"],
                "series": p["series"],
                "mode": p.get("mode", "local"),
                "database": p["database"],
                "port": p["port"],
            }
            for p in ctx["hub_projects"]
        ],
    }


def _build_devops_section(ctx: dict) -> dict:
    root: Path = ctx["root"]
    ws = ctx["ws_info"]
    compose_path = root / "compose.yaml"
    compose_text = read_source(compose_path) if compose_path.is_file() and not compose_path.is_symlink() else ""
    has_compose = bool(compose_text)
    hardened_odoo = all(token in compose_text for token in ("user: odoo", "cap_drop: [ALL]", "read_only: true"))
    loopback_only = "127.0.0.1:" in compose_text and "0.0.0.0:" not in compose_text
    secrets_dir = root / ".secrets"
    secrets_ok = secrets_dir.is_dir() and not secrets_dir.is_symlink() and (secrets_dir / "odoo_db").is_file()
    stack_manifest = (root / "odoo-stack.json").is_file() or (ctx["addons_dir"] / "odoo-stack.json").is_file()
    stack_lock = (root / "odoo-stack.lock.json").is_file() or (ctx["addons_dir"] / "odoo-stack.lock.json").is_file()
    dockerfile_ok = (root / "Dockerfile").is_file() or (ctx["addons_dir"] / "Dockerfile").is_file()
    port = ws["settings"]["port"] if ws else 8069

    nodes = [
        {"id": "browser", "x": 18, "y": 78, "title": "Acceso Local", "subtitle": f"127.0.0.1:{port}", "badge": "Solo loopback", "ok": loopback_only or bool(ws)},
        {"id": "odoo", "x": 214, "y": 78, "title": f"Odoo {ctx['series']}", "subtitle": "user: odoo · cap_drop ALL" if hardened_odoo else "Motor de aplicación", "badge": "read_only + :ro" if hardened_odoo else "Local", "ok": hardened_odoo},
        {"id": "db", "x": 410, "y": 22, "title": "PostgreSQL 17", "subtitle": "Red interna privada", "badge": "NOSUPERUSER" if has_compose else "Rol aislado", "ok": has_compose or bool(ws)},
        {"id": "secrets", "x": 410, "y": 132, "title": "Secretos y Addons", "subtitle": ".secrets/ (0700) + :ro", "badge": "Fuera de Git" if secrets_ok else "Sin .secrets/", "ok": secrets_ok},
        {"id": "stack", "x": 606, "y": 78, "title": "Stack Reproducible", "subtitle": "odoo-stack.lock.json", "badge": "SHA-40 fijado" if stack_lock else "Lock pendiente", "ok": stack_lock},
        {"id": "gate", "x": 796, "y": 78, "title": "CI & Gate", "subtitle": "security + style + test", "badge": "Dockerfile listo" if dockerfile_ok else "Revisión previa", "ok": dockerfile_ok and stack_lock},
    ]
    edges = [
        {"id": "e1", "x1": 190, "y1": 114, "x2": 214, "y2": 114},
        {"id": "e2", "x1": 386, "y1": 98, "x2": 410, "y2": 58},
        {"id": "e3", "x1": 386, "y1": 130, "x2": 410, "y2": 168},
        {"id": "e4", "x1": 582, "y1": 58, "x2": 606, "y2": 102},
        {"id": "e5", "x1": 582, "y1": 168, "x2": 606, "y2": 124},
        {"id": "e6", "x1": 778, "y1": 114, "x2": 796, "y2": 114},
    ]
    controls = [
        {
            "name": "Contenedor Odoo sin privilegios (user: odoo, cap_drop: ALL, read_only)",
            "detail": "Impide escalada de privilegios y escritura arbitraria dentro del contenedor.",
            "status": "ok" if hardened_odoo else "info",
            "label": "Activo en compose.yaml" if hardened_odoo else "No aplica / fuentes locales",
        },
        {
            "name": "Exposición de red restringida a loopback (127.0.0.1)",
            "detail": "Evita publicar puertos de desarrollo o PostgreSQL a toda la red LAN.",
            "status": "ok" if (loopback_only or bool(ws)) else ("warn" if has_compose else "info"),
            "label": "127.0.0.1 verificado" if (loopback_only or bool(ws)) else (
                "Revisar puertos en compose.yaml" if has_compose else "Sin compose.yaml"
            ),
        },
        {
            "name": "Secretos aislados fuera de Git (.secrets/ 0700)",
            "detail": "El panel comprueba su existencia sin abrir ni mostrar jamás su contenido.",
            "status": "ok" if secrets_ok else "info",
            "label": "Protegido" if secrets_ok else "Sin .secrets/ Docker",
        },
        {
            "name": " Repositorios fijados por commit SHA-40 (odoo-stack.lock.json)",
            "detail": "Garantiza despliegues reproducibles entre local, staging y producción.",
            "status": "ok" if stack_lock else ("warn" if stack_manifest else "info"),
            "label": "Fijado" if stack_lock else ("Falta stack lock" if stack_manifest else "Opcional (odoo-dev stack init)"),
        },
    ]
    return {"nodes": nodes, "edges": edges, "controls": controls}


def collect_panel_data(target: str | Path = ".", odoo_version: str = "", *, live_api: bool = False) -> dict:
    """Gather a complete, strictly read-only snapshot of environment, DevOps, security, tests & graph."""
    ctx = _resolve_target_context(target, odoo_version)
    ver = ctx["series"]
    addons_dir: Path = ctx["addons_dir"]

    scan = inspect_project(addons_dir, _review=True) if addons_dir.is_dir() else {"addon_count": 0, "addons": []}
    has_addons = bool(scan.get("addon_count"))

    # 1. Environment & DevOps
    env_section = _build_environment_section(ctx)
    devops_section = _build_devops_section(ctx)

    # 2. Graph, Security, Style, Tests, i18n, Risk
    findings_out: list[dict] = []
    sec_errors = sec_warnings = style_total = 0
    modules_table: list[dict] = []
    with_tests = total_test_methods = 0

    if has_addons:
        sec = security_review(addons_dir, ver)
        proj = review_project(addons_dir, ver)
        sty = style_review(addons_dir, ver)
        sec_rules = {f["rule"] for f in sec["findings"]}

        idx_counter = 0
        for row in proj["findings"]:
            if row["rule"] == "project.empty":
                continue
            idx_counter += 1
            src = "security" if row["rule"] in sec_rules or row["rule"].startswith(("acl.", "sql.", "code.", "http.", "sudo")) else "validation"
            if src == "security":
                if row["severity"] == "error":
                    sec_errors += 1
                else:
                    sec_warnings += 1
            loc = f"{row['file']}:{row['line']}" if row.get("line") else str(row["file"])
            findings_out.append({
                "key": f"p-{idx_counter}",
                "source": src,
                "source_label": "Seguridad Strix" if src == "security" else "Validación",
                "severity": "error" if row["severity"] == "error" else "warning",
                "rule": row["rule"],
                "location": loc,
                "message": row["message"],
            })

        for row in sty["findings"]:
            idx_counter += 1
            style_total += 1
            loc = f"{row['file']}:{row['line']}" if row.get("line") else str(row["file"])
            findings_out.append({
                "key": f"s-{idx_counter}",
                "source": "style",
                "source_label": "Estilo OCA",
                "severity": "error" if row["severity"] == "error" else "warning",
                "rule": row["rule"],
                "location": loc,
                "message": row["message"],
            })

        findings_out.sort(key=lambda item: (item["severity"] != "error", item["source"] != "security", item["location"]))

        i18n_data = maintain_i18n(addons_dir)
        i18n_by_addon = {r["addon"]: r for r in i18n_data["reports"]}
        for addon_meta in scan["addons"]:
            folder = addons_dir / addon_meta["path"]
            t_metrics = _count_test_metrics(folder)
            if t_metrics["test_methods"] > 0:
                with_tests += 1
            total_test_methods += t_metrics["test_methods"]
            rep = i18n_by_addon.get(addon_meta["name"], {"po_files": []})
            po_list = rep["po_files"]
            if po_list:
                avg_pct = round(sum(p["coverage_pct"] for p in po_list) / len(po_list), 1)
                langs = ", ".join(Path(p["file"]).stem for p in po_list)
                i18n_label = f"{avg_pct}% ({langs})"
            else:
                avg_pct = 0.0
                i18n_label = "Sin .po"
            modules_table.append({
                "name": addon_meta["name"],
                "version": addon_meta.get("version") or ver,
                **t_metrics,
                "i18n_pct": avg_pct,
                "i18n_label": i18n_label,
            })

        graph = build_graph(addons_dir, ver)
        risk_rep = assess_risk(addons_dir, ver)
        risk_level = risk_rep["level"]
        risk_factors = [f"{f['file']}:{f['line'] or '?'} · {f['message']}" for f in risk_rep["findings"][:10]]
    else:
        graph = {"nodes": [], "links": []}
        risk_level = "low"
        risk_factors = []

    checklist = [
        {
            "id": "static_sec",
            "title": "Sin errores críticos de seguridad estática (Strix)",
            "detail": f"{sec_errors} errores y {sec_warnings} avisos detectados.",
            "ok": sec_errors == 0 and has_addons,
        },
        {
            "id": "tests_present",
            "title": "Todos los módulos propios cuentan con tests automatizados",
            "detail": f"{with_tests} de {len(modules_table)} módulos tienen métodos test_*.",
            "ok": has_addons and with_tests == len(modules_table),
        },
        {
            "id": "oca_style",
            "title": "Convenciones de mantenibilidad y estilo OCA revisadas",
            "detail": f"{style_total} observaciones de estilo estático.",
            "ok": has_addons and style_total == 0,
        },
        {
            "id": "runtime_ci",
            "title": "Ejecución real de pruebas en Odoo y evidencia de CI (gate)",
            "detail": "El panel es de solo lectura: requiere correr './odoo-local test' y 'odoo-dev gate' en CI protegido.",
            "ok": False,
        },
    ]

    return {
        "ok": True,
        "read_only": True,
        "ui_engine": "owl-3-signals",
        "live_api": live_api,
        "series": ver,
        "runtime_validation": "not-run",
        "environment": env_section,
        "devops": devops_section,
        "graph": {
            "node_count": len(graph["nodes"]),
            "edge_count": len(graph["links"]),
            "nodes": graph["nodes"][:400],
            "links": graph["links"][:800],
        },
        "security_and_style": {
            "security_errors": sec_errors,
            "security_warnings": sec_warnings,
            "style_total": style_total,
            "total": len(findings_out),
            "findings": findings_out[:300],
        },
        "tests_and_i18n": {
            "addon_count": len(modules_table),
            "with_tests": with_tests,
            "total_test_methods": total_test_methods,
            "modules": modules_table,
        },
        "delivery": {
            "risk": risk_level,
            "risk_label": RISK_LABELS.get(risk_level, risk_level),
            "factors": risk_factors,
            "release_status": "blocked",
            "checklist": checklist,
        },
    }


def render_panel_html(snapshot: dict) -> str:
    """Build a single self-contained, CSP-locked HTML document embedding Owl 3 and the snapshot."""
    css, owl_js, app_js = _load_ui_assets()
    safe_json = (
        json.dumps(snapshot, ensure_ascii=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="classification" content="odoo-dev-private-map">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp_policy()}">
<title>Odoo Dev · Centro Visual Owl 3 ({snapshot['series']})</title>
<style>{css}</style>
</head>
<body>
<div id="app"></div>
<script type="application/json" id="odoo-dev-panel-data">{safe_json}</script>
<script>{owl_js}</script>
<script>{app_js}</script>
</body>
</html>
"""


def export_panel_html(target: str | Path, output_file: str | Path, odoo_version: str = "", *, dry_run: bool = False) -> dict:
    snapshot = collect_panel_data(target, odoo_version, live_api=False)
    dest = Path(output_file).expanduser()
    if dest.suffix.lower() != ".html":
        raise ValueError("El archivo exportado con --export debe terminar en .html.")
    if dest.is_symlink() or (dest.parent.exists() and dest.parent.is_symlink()):
        raise ValueError(f"No se permite exportar sobre enlaces simbólicos: {dest}.")
    resolved_dest = dest.parent.resolve() / dest.name if dest.parent.exists() else dest.resolve()
    if resolved_dest.exists():
        if not resolved_dest.is_file():
            raise ValueError(f"{resolved_dest} no es un archivo regular.")
        existing_head = resolved_dest.read_bytes()[:512]
        if b'content="odoo-dev-private-map"' not in existing_head:
            raise ValueError(
                f"El archivo {resolved_dest} ya existe y no es un panel previo de odoo-dev. Elige otra ruta."
            )
    if not dry_run:
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        html = render_panel_html(snapshot)
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=dest.parent, delete=False) as tmp:
            tmp.write(html)
            staged = Path(tmp.name)
        staged.chmod(0o600)
        staged.replace(resolved_dest)
    return {
        "ok": True,
        "mode": "export",
        "dry_run": dry_run,
        "exported_html": str(resolved_dest),
        "series": snapshot["series"],
        "ui_engine": "owl-3-signals",
        "read_only": True,
        "addons": snapshot["tests_and_i18n"]["addon_count"],
        "findings": snapshot["security_and_style"]["total"],
        "runtime_validation": "not-run",
    }


def _validate_loopback(host: str, port: int) -> tuple[str, int]:
    clean_host = (host or "127.0.0.1").strip()
    if clean_host not in ALLOWED_HOSTS:
        raise ValueError(
            f"Por seguridad, el panel visual solo puede escuchar en loopback (127.0.0.1, localhost o ::1), no en {clean_host!r}."
        )
    if type(port) is not int or not (port == 0 or 1024 <= port <= 65535):
        raise ValueError("Indica un puerto local entre 1024 y 65535.")
    return clean_host, port


def panel_url(host: str, port: int) -> str:
    return f"http://[{host}]:{port}/" if ":" in host else f"http://{host}:{port}/"


class _LoopbackServer(ThreadingHTTPServer):
    daemon_threads = True


class _LoopbackServerV6(_LoopbackServer):
    address_family = socket.AF_INET6


def make_panel_server(target: str | Path = ".", odoo_version: str = "", host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create a strictly read-only loopback HTTP server (GET only) for the Owl 3 panel."""
    clean_host, clean_port = _validate_loopback(host, port)
    # Validate target upfront so invalid paths fail immediately before binding.
    collect_panel_data(target, odoo_version, live_api=True)
    server_cls = _LoopbackServerV6 if clean_host == "::1" else _LoopbackServer
    server = server_cls((clean_host, clean_port), None)
    bound_port = server.server_address[1]
    # Only same-machine names are accepted in the Host header: a DNS-rebinding page
    # (evil.example resolving to 127.0.0.1) cannot read the snapshot.
    allowed_hosts = {
        value
        for name in ("127.0.0.1", "localhost", "[::1]")
        for value in (name, f"{name}:{bound_port}")
    }

    class ReadOnlyPanelHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_security_headers(self, content_type: str, length: int) -> None:
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(length))
            self.send_header("Content-Security-Policy", csp_policy())
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")

        def _reject_mutation(self) -> None:
            body = json.dumps({"ok": False, "error": "Panel estrictamente de solo lectura: solo se permite GET."}).encode("utf-8")
            self.send_response(405)
            self.send_header("Allow", "GET")
            self._send_security_headers("application/json; charset=utf-8", len(body))
            self.end_headers()
            self.wfile.write(body)

        do_POST = _reject_mutation
        do_PUT = _reject_mutation
        do_DELETE = _reject_mutation
        do_PATCH = _reject_mutation
        do_OPTIONS = _reject_mutation

        def _foreign_host(self) -> bool:
            host_header = (self.headers.get("Host") or "").strip().lower()
            if host_header in allowed_hosts:
                return False
            body = json.dumps({"ok": False, "error": "Host no permitido: el panel solo responde en loopback."}).encode("utf-8")
            self.send_response(403)
            self._send_security_headers("application/json; charset=utf-8", len(body))
            self.end_headers()
            self.wfile.write(body)
            return True

        def do_GET(self) -> None:
            if self._foreign_host():
                return
            route = self.path.partition("?")[0]
            if route in ("/", "/index.html"):
                snap = collect_panel_data(target, odoo_version, live_api=True)
                body = render_panel_html(snap).encode("utf-8")
                self.send_response(200)
                self._send_security_headers("text/html; charset=utf-8", len(body))
                self.end_headers()
                self.wfile.write(body)
                return
            if route == "/api/snapshot":
                snap = collect_panel_data(target, odoo_version, live_api=True)
                body = json.dumps(snap, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self._send_security_headers("application/json; charset=utf-8", len(body))
                self.end_headers()
                self.wfile.write(body)
                return
            body = json.dumps({"ok": False, "error": "Ruta no encontrada."}).encode("utf-8")
            self.send_response(404)
            self._send_security_headers("application/json; charset=utf-8", len(body))
            self.end_headers()
            self.wfile.write(body)

    server.RequestHandlerClass = ReadOnlyPanelHandler
    return server


def configure(parser) -> None:
    parser.add_argument("path", nargs="?", default=".",
                        help="Carpeta del proyecto, mono-ambiente, Hub o addons (por defecto '.').")
    parser.add_argument("-v", "--odoo-version", default="",
                        help="Serie de Odoo (ej. 18 o 19; se detecta sola en un workspace o Hub).")
    parser.add_argument("--export", default="",
                        help="Guardar el panel Owl 3 autocontenido en un archivo .html offline (0600).")
    parser.add_argument("--serve", action="store_true",
                        help="Levantar el servidor local de solo lectura en http://127.0.0.1:PUERTO.")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Interfaz loopback local (solo 127.0.0.1, localhost o ::1).")
    parser.add_argument("--port", type=int, default=8765,
                        help="Puerto HTTP local en loopback (por defecto 8765).")
    parser.add_argument("--open", action="store_true",
                        help="Abrir el navegador local automáticamente al iniciar --serve.")


def panel_summary(result: dict) -> str:
    if result.get("mode") == "export":
        prefix = "Vista previa de exportación (sin escribir)" if result.get("dry_run") else "Panel Owl 3 exportado"
        return (
            f"{prefix} · {result['exported_html']}\n"
            f"Odoo {result['series']} · {result['addons']} módulos · {result['findings']} hallazgos · Solo lectura"
        )
    env = result["environment"]
    sec = result["security_and_style"]
    tst = result["tests_and_i18n"]
    return "\n".join([
        f"Centro Visual Owl 3 (solo lectura) · Odoo {result['series']} · {env['kind_label']}",
        f"Raíz · {env['root_label']} ({env['mode_label']})",
        f"Seguridad y estilo · {sec['security_errors']} errores, {sec['security_warnings']} avisos, {sec['style_total']} observaciones OCA",
        f"Tests detectados · {tst['with_tests']}/{tst['addon_count']} módulos ({tst['total_test_methods']} métodos test_*) · ejecución: {result['runtime_validation']}",
        "Para abrir en navegador usa: odoo-dev panel --serve (o exporta offline con --export panel.html).",
    ])


def execute(args) -> dict | str:
    _validate_loopback(args.host, args.port)
    if args.export:
        res = export_panel_html(args.path, args.export, args.odoo_version, dry_run=args.dry_run)
        return res if args.json else panel_summary(res)
    if args.serve and not (args.dry_run or args.no_input):
        server = make_panel_server(args.path, args.odoo_version, host=args.host, port=args.port)
        url = panel_url(args.host.strip(), server.server_address[1])
        print(f"Centro Visual Owl 3 (SOLO LECTURA) escuchando en {url} · Pulsa Ctrl+C para detener.", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        done = {"ok": True, "mode": "served", "url": url, "read_only": True}
        return done if args.json else f"Servidor detenido · {url}"
    snap = collect_panel_data(args.path, args.odoo_version, live_api=False)
    return snap if args.json else panel_summary(snap)
