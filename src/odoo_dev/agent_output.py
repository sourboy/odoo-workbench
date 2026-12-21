"""Small, read-only decision views for agents. Full evidence stays in --json."""
import json
import re

FORMATS = ("human", "json", "compact", "toon")
RELEASE = ("preflight", "analyze", "gate")


def compact_plan(plan):
    return {"version": (plan["version"] or {}).get("version"), "missing_context": plan["missing_context"],
            "workflow": {k: plan["workflow"][k] for k in ("recommended", "workflow", "steps")},
            "reuse": [c["addon"] for c in plan["reuse_review"]["candidates"]],
            "challenge": plan["challenge"], "case_checks": plan["case_checks"],
            "reuse_status": plan["reuse_review"]["status"], "approach": plan["workload"]["approach"],
            "skills": [s["path"] for s in plan["task_skills"]], "release_status": plan["release_status"],
            "ux": {"view": plan["experience"]["view"], "reference": plan["experience"]["reference"],
                   "widgets": [w["name"] for w in plan["experience"]["widgets"]]},
            "after_change": plan["after_change"], "deployment": plan["deployment"]}


def serialize(payload, fmt):
    if fmt == "toon":
        from toon_format import encode
        return encode(payload)
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _pick(row, keys):
    return {key: row[key] for key in keys.split() if key in row}


def _evidence(data, output):
    """Bound each collection and make omissions explicit, including blocker counts."""
    fields = {
        "findings": "rule severity file line message",
        "actions": "priority title skill",
        "case_checks": "id skill reference origin_series different_series probe",
        "references": "file line symbol change consumer evidence",
        "acceptance_cases": "id",
        "relations": "source target confidence",
        "widgets": "name status",
        "candidates": "addon repository",
        "addons": "name series_hint depends",
        "checks": "model kind name status review_alternative",
        "etapas": "accion skill",
    }
    for key in (*fields, "errors", "warnings", "problems", "unresolved", "source_problems",
                "test_addons", "missing_context", "skills", "reuse", "modules", "duplicate_names"):
        values = data.get(key)
        if not isinstance(values, list) or not values:
            continue
        if key == "checks" and isinstance(values[0], dict):
            values = sorted(values, key=lambda v: v.get("status") == "found")
        if key == "findings":
            values = sorted(values, key=lambda v: isinstance(v, dict) and
                            v.get("severity") not in ("critical", "high", "error"))
        limit = 5 if key != "acceptance_cases" else 12
        output[key] = [_pick(v, fields[key]) if key in fields and isinstance(v, dict) else v
                       for v in values[:limit]]
        if len(values) > limit:
            output.setdefault("omitted", {})[key] = len(values) - limit


def decision(command, result, *, failed=False, version="", dry_run=False):
    """Never treat a successful query or a preview as approval to ship."""
    data = result if isinstance(result, dict) else {}
    if command == "plan" and "engineering" in data:
        data = compact_plan(data)
    out = {"command": command, "ok": not failed}
    series = data.get("series") or (data.get("version") if command == "plan" else version)
    if isinstance(series, str) and re.fullmatch(r"(?:1[5-9]|20)(?:\.0)?", series):
        out["series"] = series.split(".")[0] + ".0"
    out.update(_pick(data, "error help suggestion status release_status runtime_validation risk level "
                           "checked required_evidence dry_run skipped files agent path addon approach view "
                           "experiment nodes edges total_relations confidence coverage recommended flujo pendiente"))
    if dry_run:
        out["dry_run"] = True
    if command in RELEASE and (failed or dry_run):
        out["release_status"] = "blocked"
    if data.get("workflow"):
        flow = data["workflow"]
        out["workflow"] = flow.get("workflow") if isinstance(flow, dict) else flow
    if command == "plan" and "challenge" in data:
        out["challenge"] = _pick(data["challenge"], "question red")
        out["ux"] = data["ux"]
    if command in ("sources", "setup") and "sources" in data:
        state = data["sources"] if command == "setup" else data
        out["available"] = sorted(state["sources"])
        out["missing"] = state["missing"]
    if command == "doctor":
        out.update(_pick(data, "version python reviewed_documents skills operations adapters_installed"))
    if command == "tools":
        out["operations"] = list(data)
    if command == "learn":
        out.update(_pick(data, "automatic enabled checks"))
    if isinstance(result, str):
        out["text"] = result[:1600]
        if len(result) > 1600:
            out["omitted"] = {"characters": len(result) - 1600}
    _evidence(data, out)
    for key in ("reports", "report_candidates"):
        reports = data.get(key)
        if isinstance(reports, dict) and reports:
            out[key] = list(reports)[:5]
            if len(reports) > 5:
                out.setdefault("omitted", {})[key] = len(reports) - 5
    for key in ("unresolved", "errors", "warnings", "omitted_addons"):
        if type(data.get(key)) is int and data[key]:
            out[key] = data[key]
    if isinstance(data.get("review"), list) and data["review"]:
        out["review"] = [_pick(v, "file line rule severity message") for v in data["review"][:4]]
        if len(data["review"]) > 4:
            out.setdefault("omitted", {})["review"] = len(data["review"]) - 4
    if command == "inspect":
        out.update(_pick(data, "addon_count manifest_hints mixed_series runtime_version"))
    if command == "setup":
        out.update(_pick(data.get("workflow", {}), "options recommended"))
    if command == "workspace" and "settings" in data:
        out.update(_pick(data["settings"], "series name port"))
    if command == "wiki":
        out.update(_pick(data, "cases validation drafts"))
    if command == "maintain":
        out.update(_pick(data, "action database mode executed selection addons_checked verified_files target_dir"))
        if isinstance(data.get("addons"), list):
            out["addons"] = data["addons"][:15]
        if isinstance(data.get("artifacts"), list):
            out["artifacts"] = data["artifacts"]
    if command == "stack":
        out.update(_pick(data, "base_image digest_pinned repositories_checked addons_checked"))
        repos = data.get("repositories")
        if isinstance(repos, list) and repos:
            out["repositories"] = [_pick(r, "name kind path branch commit dirty") for r in repos[:15]]
            if len(repos) > 15:
                out.setdefault("omitted", {})["repositories"] = len(repos) - 15
    if command == "probe":
        out.update(_pick(data, "action profile url database server_version server_serie protocol_used "
                               "read_only count model view_type view_id view_name token_env token_present"))
        if isinstance(data.get("arch"), str) and data["arch"]:
            out["arch"] = data["arch"][:1600]
            if len(data["arch"]) > 1600:
                out.setdefault("omitted", {})["arch_characters"] = len(data["arch"]) - 1600
        for key in ("profiles", "fields", "records"):
            items = data.get(key)
            if isinstance(items, list) and items:
                out[key] = items[:15]
                if len(items) > 15:
                    out.setdefault("omitted", {})[key] = len(items) - 15
    if command == "ask":
        out.update(_pick(data, "model host local_only advisory_only context_chars"))
        if isinstance(data.get("answer"), str):
            out["answer"] = data["answer"][:1600]
            if len(data["answer"]) > 1600:
                out.setdefault("omitted", {})["answer_characters"] = len(data["answer"]) - 1600
    if isinstance(data.get("changes"), dict):
        out["changed_addons"] = list(data["changes"])[:10]
        if len(data["changes"]) > 10:
            out.setdefault("omitted", {})["changed_addons"] = len(data["changes"]) - 10
    if command in ("docs", "call", "wiki", "workspace", "workflow", "design", "install", "update", "init", "guard"):
        out.update(_pick(data, "title chapters options steps guide example series directory projects "
                               "name edition port local results entries matches installed detected available next"))
        for key in ("chapters", "projects", "entries", "matches", "results"):
            if out.get(key) and len(serialize(out[key], "json")) > 2400:
                if key == "chapters":
                    out["chapters"] = [_pick(item, "number title") for item in data["chapters"]]
                    out.setdefault("omitted", {})["bodies"] = len(out["chapters"])
                else:
                    out.setdefault("omitted", {})[key] = len(out.pop(key))

    stops = []
    if dry_run:
        stops.append("preview_only")
    if failed:
        stops.append("command_failed" if "error" in data else "checks_failed")
    if command in ("plan", "debug", "inspect", "ask") and not failed and not out.get("series"):
        stops.append("confirm_series")
    if command in ("sources", "setup") and not out.get("available"):
        stops.append("verify_sources")
    if data.get("status") == "triage_required":
        stops.append("reproduce_first")
    if data.get("missing_context"):
        stops.append("missing_context")
    if data.get("unresolved") or data.get("source_problems"):
        stops.append("verify_sources")
    if (data.get("risk") or data.get("level")) in ("high", "critical"):
        stops.append("risk_review")
    if data.get("runtime_validation") in ("not-run", "failed"):
        stops.append("tests_pending" if data["runtime_validation"] == "not-run" else "tests_failed")
    if out.get("release_status") in ("blocked", "requires_project_validation"):
        stops.append("release_blocked")
    if out.get("omitted") or out.get("omitted_addons"):
        stops.append("read_full_json")
    out["stop_reasons"] = stops
    out["next_actions"] = _next(command, out, data)
    return out


def _next(command, out, data):
    """Only suggest read operations. No paths, task strings or shell from a project."""
    if "error" in data:
        return [["odoo-dev", "help", command]] if command != "unknown" else [["odoo-dev", "--help"]]
    version = ["-v", out["series"]] if "series" in out and isinstance(out["series"], str) else []
    if command in ("plan", "debug", "inspect") and not version:
        return [["odoo-dev", "sources", "--format", "compact"]]
    if data.get("unresolved"):
        return [["odoo-dev", "help", "verify"]]
    if data.get("source_problems"):
        return [["odoo-dev", "sources", *version, "--format", "compact"]]
    if command in ("debug", "plan") and data.get("case_checks"):
        case = data["case_checks"][0]
        if (re.fullmatch(r"[a-z_]+/odoo_[a-z0-9_]+", case.get("skill", "")) and
                re.fullmatch(r"[a-z0-9_][a-z0-9_-]*\.md", case.get("reference", ""))):
            return [["odoo-dev", "read", case["skill"], "--reference", case["reference"], *version]]
    skills = [row["skill"] for row in data.get("actions", []) if isinstance(row, dict) and "skill" in row]
    if command in ("plan", "ask"):
        skills.extend(data.get("skills", []))
    if command == "debug":
        skills.append(data.get("skill"))
    for skill in skills:
        if isinstance(skill, str) and re.fullmatch(r"[a-z_]+/odoo_[a-z0-9_]+", skill):
            return [["odoo-dev", "read", skill, *version]]
    help_for = {"doctor": "setup", "setup": "workspace", "inspect": "verify", "verify": "review", "risk": "impact", "impact": "test",
                "ux": "verify", "analyze": "test", "preflight": "test", "gate": "gate", "style": "review", "probe": "probe", "stack": "audit-compose", "maintain": "maintain",
                "sources": "verify", "test": "analyze", "install": "plan", "design": "reuse"}
    return [["odoo-dev", "help", help_for.get(command, command)]]
