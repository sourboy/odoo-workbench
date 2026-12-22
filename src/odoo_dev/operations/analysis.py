"""Project operations shared by adapters. Return data, never terminal or JSON output."""
from pathlib import Path

from ..addon_validation import validate_addon
from ..impact import analyze_changes
from ..improvements import analyze as enrich
from ..inventory import inspect_project
from ..native import verify as verify_native
from ..odoo_graph import build_graph, export_private, summarize
from ..preflight import preflight, preflight_git
from ..project import review_project, project_checks
from ..security_review import security_review
from ..style import style_review


def inspect(path, *, full=False):
    return inspect_project(Path(path), full=full)


def validate(path, version):
    return validate_addon(Path(path), version)


def _strict(result, strict):
    if strict and result["warnings"]:
        result["ok"] = False
    return result


def review(path, version, *, strict=False):
    return _strict(review_project(Path(path), version), strict)


def security(path, version, *, strict=False):
    return _strict(security_review(Path(path), version), strict)


def style(path, version, *, strict=False):
    return _strict(style_review(Path(path), version), strict)


def overview(path, version):
    """Keep infrastructure and finding classification on the same scan."""
    root = Path(path)
    scan = inspect_project(root, _review=True)
    if not scan["addon_count"]:
        return {"inventory": scan}
    report, security_data = project_checks(root, version, scan)
    return {"inventory": scan, "review": report, "security": security_data, "style": style(root, version)}


def graph(path, version, *, symbol="", depth=2, graphify=False, output=None, raw=False):
    data = build_graph(path, version, graphify)
    if raw:
        return data
    result = summarize(data, symbol, depth)
    if output:
        export_private(data, output, path)
        result["exported"] = True
    return result


def impact(path, version, *, before=None, base=None, strict=False, run=False):
    if bool(before) == bool(base):
        raise ValueError("Elige una carpeta anterior o una referencia de Git.")
    if before:
        return analyze_changes(Path(path), Path(before), version, strict=strict, run=run)
    from ..git_base import compare_git
    return compare_git(path, base, version, strict=strict, run=run)


def assess(path, version="", *, before="", base=None, source="", previous_version="",
           previous_source="", choice="", config=None, count=0, detailed=False,
           graphify=False, dashboard=None, vault=None, online=False):
    if base and before:
        raise ValueError("Elige --base o --before.")
    options = dict(source=source, previous_version=previous_version,
                   previous_source=previous_source, choice=choice, count=count)
    if config is not None:
        options["config"] = config
    if base:
        result = preflight_git(path, version, base, **options)
    else:
        result = preflight(path, version, before=before, **options)
    if detailed:
        return enrich(result, graphify=graphify, dashboard=dashboard, vault=vault, online=online)
    return result


def verify(version, *, source="", project="", model="", methods=(), fields=(), addons=(),
           previous_version="", previous_source="", before="", online=False):
    result = verify_native(version, source=source, project=project, model=model, methods=methods,
                           fields=fields, addons=addons, previous_version=previous_version,
                           previous_source=previous_source, before=before)
    if online:
        from ..context_docs import documentation
        result["documentation"] = documentation(version, result["checked"], online=True)
    return result
