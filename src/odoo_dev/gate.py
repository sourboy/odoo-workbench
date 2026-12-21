"""Release precondition for a protected pipeline. Never signs evidence or deploys."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import time

from .native import verify
from .checksums import tree_hash
from .project import inspect_project, read_source, review_project
from .risk import assess_risk
from .sources import series
from .workflows import workflow
from .workspace import review_scope


def canonical(data):
    return json.dumps(data, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def _proof(doc, fingerprint, required, targets, version):
    if doc is None:
        return ["Falta --evidence con resultados firmados del pipeline protegido."]
    key = os.environ.get("ODOO_DEV_GATE_KEY", "").encode()
    if len(key) < 32:
        return ["La verificación requiere ODOO_DEV_GATE_KEY de al menos 32 bytes en un entorno protegido."]
    if not isinstance(doc, dict) or not isinstance(doc.get("payload"), dict):
        return ["Formato de evidencia incorrecto."]
    payload, signature = doc["payload"], doc.get("hmac_sha256")
    expected = hmac.new(key, canonical(payload), "sha256").hexdigest()
    if not isinstance(signature, str) or not re.fullmatch("[a-f0-9]{64}", signature) or not hmac.compare_digest(signature, expected):
        return ["Firma de evidencia inválida."]
    if payload.get("fingerprint") != fingerprint:
        return ["Evidencia de otro candidato, fuentes, artefacto o política."]
    stamp = payload.get("issued_at")
    if type(stamp) is not int or not 0 <= time.time() - stamp <= 86400:
        return ["Evidencia fuera de la ventana de 24 horas."]
    checks, tests = payload.get("checks"), payload.get("tests")
    if not isinstance(checks, dict) or not isinstance(tests, dict):
        return ["Faltan controles o pruebas por módulo."]
    errors = []
    for name in required:
        row = checks.get(name)
        if (not isinstance(row, dict) or row.get("status") != "passed"
                or not isinstance(row.get("reference"), str) or not row["reference"].strip()):
            errors.append(f"Control pendiente o fallido · {name}")
            continue
        if name == "load":
            for metric in ("rows", "peak_mib", "budget_mib", "p95_ms", "budget_ms"):
                value = row.get(metric)
                if type(value) not in (float, int) or not 0 < value < 1e18 or (metric == "rows" and type(value) is not int):
                    errors.append(f"Falta una medición válida · {metric}")
                    break
            else:
                if row["peak_mib"] > row["budget_mib"] or row["p95_ms"] > row["budget_ms"]:
                    errors.append("Carga fuera del presupuesto de memoria o latencia.")
    for addon in targets:
        stages = tests.get(addon)
        for stage in ("install", "upgrade"):
            row = stages.get(stage) if isinstance(stages, dict) else None
            if (not isinstance(row, dict) or row.get("ok") is not True or row.get("observed_series") != version
                    or type(row.get("tests")) is not int or row["tests"] < 1
                    or row.get("errors_in_log") is not False or type(row.get("exit_code")) is not int
                    or row["exit_code"] != 0 or row.get("failed_tests") != []):
                errors.append(f"Prueba ausente o fallida · {addon} / {stage}")
    return errors


def assess_candidate(project, version, *, source="", before="", count=0, previous_version="", previous_source="",
                     choice="", config=None, artifact=""):
    root, target, source, extras = review_scope(project, version, source)
    if previous_source and not previous_version:
        raise ValueError("Indica --from-version para la fuente anterior.")
    previous_paths = ()
    if before:
        before, _, previous_source, previous_paths = review_scope(before, previous_version or target, previous_source)
    version = target
    flow = workflow("migration" if previous_version else "release", choice, config=config)
    selected = flow["workflow"]
    if selected == "migration" or previous_version:
        if not before or not previous_version:
            raise ValueError("La migración exige --from-version y --before con el árbol de origen.")
    digest = tree_hash(root)
    baseline = tree_hash(before) if before else None
    risks = assess_risk(root, version, count=count, before=before, previous_version=previous_version)
    review = review_project(root, version)
    errors = list(risks["errors"])
    if not review["ok"]:
        errors.append("Corregir errores de odoo-dev review.")
    if not review["security"]["ok"]:
        errors.append("Resolver bloqueos de odoo-dev security y repetir el control.")
    native = verify(version, project=root, source=source, previous_version=previous_version,
                    previous_source=previous_source if previous_version else "", before=before if previous_version else "",
                    extra_paths=extras, previous_paths=previous_paths)
    if not native["ok"]:
        errors.append("Resolver dependencias y referencias sin verificar en odoo-dev verify.")
    targets = risks["test_addons"]
    if not targets:
        errors.append("Sin módulos actuales seleccionados. Revisar alcance y revisión base.")
    required = {"security", "staging", "permissions", "review", *risks["required_evidence"]}
    if selected == "fix":
        required.add("regression")
    if selected == "report" or "render" in flow["steps"] or risks["report_candidates"]:
        required.update(("render", "reconciliation"))
    if selected == "bigdata":
        required.update(("load", "reconciliation"))
    if previous_version:
        required.update(("migration", "restore", "integrity", "reconciliation"))
    required.add("restore")
    if not before:
        required.add("change_scope")
    if risks["references"]:
        required.add("regression")
    if "measure" in flow["steps"]:
        required.add("load")
    if risks["level"] in {"high", "critical"}:
        required.add("risk_approval")
    if review["warnings"] or risks["warnings"]:
        required.add("warnings_review")
    if not native["checked"]:
        required.add("source_review")
    module_hashes = {item["name"]: tree_hash(root / item["path"])
                     for item in inspect_project(root, _review=True)["addons"] if item["name"] in targets}
    if digest != tree_hash(root) or (before and baseline != tree_hash(before)):
        raise ValueError("Se modificó el código durante la verificación. Repetir sobre un candidato inmutable.")
    request = {"policy": 2, "series": target, "from": series(previous_version) if previous_version else None,
               "workflow": selected, "steps": flow["steps"], "artifact": artifact, "candidate": digest,
               "baseline": baseline, "modules": module_hashes, "source": native["files_sha256"],
               "previous_source": native.get("migration", {}).get("source_sha256"),
               "record_count": count, "checks": sorted(required), "test_addons": targets}
    return root, request, risks, review, native, errors


def delivery_gate(project, version, *, source="", before="", count=0, previous_version="", previous_source="",
                  choice="", config=None, artifact="", evidence=None, receipt_dir=None):
    root, request, risks, review, native, errors = assess_candidate(
        project, version, source=source, before=before, count=count, previous_version=previous_version,
        previous_source=previous_source, choice=choice, config=config, artifact=artifact)
    if not re.fullmatch("sha256:[a-f0-9]{64}", artifact):
        errors.append("Falta el digest SHA-256 del artefacto que se va a desplegar.")
    target, targets, required = request["series"], request["test_addons"], request["checks"]
    fingerprint = hashlib.sha256(canonical(request)).hexdigest()
    document = json.loads(read_source(Path(evidence))) if evidence else None
    errors.extend(_proof(document, fingerprint, sorted(required), targets, target))
    if receipt_dir and not errors:
        directory = Path(receipt_dir).resolve()
        if directory.is_relative_to(root):
            raise ValueError("Guarda las aprobaciones fuera del árbol del candidato.")
        expires = document["payload"]["issued_at"] + 86400
        directory.mkdir(parents=True, exist_ok=True)
        for name, checksum in request["modules"].items():
            with (directory / (name + ".json")).open("x", encoding="utf-8") as output:
                json.dump({"addon": name, "series": target, "sha256": checksum, "expires_at": expires,
                           "flow": request["workflow"], "steps": request["steps"], "fingerprint": fingerprint,
                           "risk": risks["level"], "from": request["from"], "artifact": artifact}, output)
    return {"ok": not errors, "release_status": "blocked" if errors else "checks_passed",
            "fingerprint": fingerprint, "request": request, "errors": errors, "risk": risks["level"],
            "warnings": risks["warnings"], "review_warnings": review["warnings"],
            "unresolved": native["unresolved"], "source_problems": native["problems"]}
