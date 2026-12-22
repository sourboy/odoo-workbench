"""Operations shared by Python, CLI and the optional MCP adapter."""
from __future__ import annotations

import os
import json

from .intents import _INTENT_MAP
from .deliberation import deliberation
from .engineering import engineering_plan
from .case_checks import case_checks
from .ux import experience_plan
from .workflows import workflow
from .addons import find_addons
from .operations import engine
from .operations.website import bundled_skills as _find_default_skills_dir
from .scaffold import addon_file_paths, addon_files
from .review_guidance import review_text
from .sizing import infrastructure_baseline
from .evidence import document_status, documents, examples, read_document
from .guidance import normalize, version_profile, compatibility, workload_decision
import re
from importlib.resources import files
from pathlib import Path


# ── Locate the skills directories ─────────────────────────────────────────────
# Priority:
#   1. ODOO_SKILLS_DIR            → primary skills directory override
#   2. ODOO_SKILLS_EXTRA_DIRS     → extra skill roots, os.pathsep-separated
#   3. Bundled package resources  → wheel or native binary
#   4. Local source checkout      → repo-root skills/ for editable development

def _find_skill_roots() -> list[Path]:
    candidates: list[Path] = []

    primary = os.getenv("ODOO_SKILLS_DIR", "").strip()
    if primary:
        candidates.append(Path(primary).expanduser())

    extras = os.getenv("ODOO_SKILLS_EXTRA_DIRS", "")
    for raw in extras.split(os.pathsep):
        raw = raw.strip()
        if raw:
            candidates.append(Path(raw).expanduser())

    candidates.append(_find_default_skills_dir())

    resolved: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        path = candidate.resolve()
        if not path.is_dir():
            raise FileNotFoundError(f"Configured skills directory not found: {path}")
        key = str(path)
        if key not in seen:
            resolved.append(path)
            seen.add(key)

    return resolved


SKILL_ROOTS = _find_skill_roots()

# ── Helpers ────────────────────────────────────────────────────────────────────

def _all_skills() -> list[tuple[str, Path]]:
    skills: dict[str, Path] = {}
    for root in SKILL_ROOTS:
        for skill_file in sorted(root.glob("**/SKILL.md")):
            if not skill_file.resolve().is_relative_to(root.resolve()):
                continue
            skill_path = skill_file.relative_to(root).parent.as_posix()
            skills.setdefault(skill_path, skill_file.parent)
    return sorted(skills.items())


def _parse_frontmatter(text: str) -> dict[str, str]:
    """Parse YAML-like frontmatter block, including block scalars (> and |)."""
    meta: dict[str, str] = {}
    match = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not match:
        return meta
    lines = match.group(1).splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if ":" in line:
            key, _, value = line.partition(":")
            value = value.strip().strip('"')
            if value in (">", "|"):
                # YAML block scalar — collect indented continuation lines
                block_lines: list[str] = []
                i += 1
                while i < len(lines) and (not lines[i] or lines[i][0] in (" ", "\t")):
                    block_lines.append(lines[i].strip())
                    i += 1
                meta[key.strip()] = " ".join(filter(None, block_lines))
                continue
            meta[key.strip()] = value
        i += 1
    return meta


def _addon_catalog_path() -> Path:
    for root in SKILL_ROOTS:
        path = root / "addon_catalog.json"
        if path.is_file() and path.resolve().is_relative_to(root.resolve()):
            return path
    raise FileNotFoundError("No addon_catalog.json in configured skill roots")


# ── Tools ──────────────────────────────────────────────────────────────────────

def list_skills() -> str:
    """
    List all available Odoo skills with their name and description.

    Returns a formatted table so the agent can decide which skill(s) to read
    before generating code or answering questions.
    """
    rows: list[str] = ["Domain | Skill directory | Description", "--- | --- | ---"]

    for skill_path, skill_dir in _all_skills():
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        meta = _parse_frontmatter(text)

        name = meta.get("name") or skill_dir.name
        description = meta.get("description", "").replace("\n", " ").strip()
        if not description:
            body = re.sub(r"^---.*?---\n", "", text, flags=re.DOTALL).strip()
            description = next(
                (ln.lstrip("#").strip() for ln in body.splitlines() if ln.strip()),
                "",
            )

        parts = Path(skill_path).parts
        domain = parts[0] if len(parts) > 1 else ""
        rows.append(f"`{domain}` | `{skill_path}` | {description}")

    return "\n".join(rows)


def _resolve_skill(name: str) -> Path | None:
    """Resolve a skill by exact path (domain/skill) or by short name (skill)."""
    normalized = name.strip().strip("/")
    if normalized.startswith("skills/"):
        normalized = normalized[len("skills/"):]

    skills = dict(_all_skills())
    if normalized in skills:
        return skills[normalized] / "SKILL.md"

    for _skill_path, skill_dir in _all_skills():
        if skill_dir.name == normalized:
            return skill_dir / "SKILL.md"
    return None


def read_skill(skill_directory: str, odoo_version: str = "") -> str:
    """
    Read the full content of a SKILL.md file.

    Args:
        skill_directory: The skill path as shown by list_skills
                         (e.g. "models/odoo_fields", "core/odoo_testing_core"),
                         or just the short name (e.g. "odoo_fields").
                         Use "core/odoo" for the master router.
    Returns:
        Full Markdown content of the SKILL.md file.
    """
    skill_file = _resolve_skill(skill_directory)

    if skill_file is None:
        available = ", ".join(skill_path for skill_path, _ in _all_skills())
        return (
            f"ERROR: skill '{skill_directory}' not found.\n"
            f"Available skills: {available}"
        )

    try:
        content = read_document(skill_file, skill_file.parent, odoo_version)
        if skill_file.parent.name == "odoo_debugging" and odoo_version:
            from .learning import supplement
            content += supplement(odoo_version)
        return content
    except ValueError as exc:
        return f"ERROR: {exc}"


def read_skill_reference(skill_directory: str, reference: str, odoo_version: str = "") -> str:
    """
    Read a specific reference guide from a skill's references/ subdirectory.

    Many skills are split into a lightweight SKILL.md (master index) plus
    detailed reference guides in references/. Use this tool to load only
    the specific guide you need, saving tokens.

    Args:
        skill_directory: Skill path (e.g. "business/odoo_bigdata_patterns").
        reference: Reference filename without path (e.g. "batch-processing.md",
                   "anti-patterns.md"). Use read_skill() first to see the
                   available references listed in the master SKILL.md.
    Returns:
        Full content of the reference file.
    """
    skill_file = _resolve_skill(skill_directory)
    if skill_file is None:
        available = ", ".join(sp for sp, _ in _all_skills())
        return f"ERROR: skill '{skill_directory}' not found.\nAvailable: {available}"

    ref_dir = skill_file.parent / "references"
    if not ref_dir.is_dir() or not ref_dir.resolve().is_relative_to(skill_file.parent.resolve()):
        return (
            f"ERROR: skill '{skill_directory}' has no references/ directory.\n"
            f"Use read_skill('{skill_directory}') to read the full SKILL.md instead."
        )

    ref_name = reference.strip().strip("/")
    ref_file = (ref_dir / ref_name).resolve()
    if not ref_file.is_relative_to(ref_dir.resolve()) or ref_file.suffix != ".md":
        return "ERROR: reference must be a Markdown file within this skill's references directory."
    if not ref_file.is_file():
        available_refs = [f.name for f in sorted(ref_dir.glob("*.md"))]
        return (
            f"ERROR: reference '{reference}' not found in '{skill_directory}/references/'.\n"
            f"Available references: {', '.join(available_refs)}"
        )

    try:
        return read_document(ref_file, skill_file.parent, odoo_version)
    except ValueError as exc:
        return f"ERROR: {exc}"


def list_skill_references(skill_directory: str) -> str:
    """
    List all reference guides available in a skill's references/ subdirectory.

    Args:
        skill_directory: Skill path (e.g. "business/odoo_bigdata_patterns").
    Returns:
        Table of reference files with their first heading as description.
    """
    skill_file = _resolve_skill(skill_directory)
    if skill_file is None:
        return f"ERROR: skill '{skill_directory}' not found."

    ref_dir = skill_file.parent / "references"
    if not ref_dir.is_dir() or not ref_dir.resolve().is_relative_to(skill_file.parent.resolve()):
        return f"Skill '{skill_directory}' has no references/ subdirectory — read the full SKILL.md instead."

    rows = ["File | Description", "--- | ---"]
    for ref_file in sorted(ref_dir.glob("*.md")):
        if not ref_file.resolve().is_relative_to(ref_dir.resolve()):
            continue
        text = ref_file.read_text(encoding="utf-8")
        # Extract first heading as description
        desc = ""
        for line in text.splitlines():
            heading = re.match(r"^#{1,3}\s+(.+)", line)
            if heading:
                desc = heading.group(1).strip()
                break
        rows.append(f"`{ref_file.name}` | {desc}")

    return "\n".join(rows)


def search_skills(query: str) -> str:
    """
    Search across all skills by keyword or development intent.

    Performs a case-insensitive search through every SKILL.md and returns
    the names of matching skills with short surrounding context snippets.

    Args:
        query: A keyword, method name, concept, or intent string.
               Examples: "computed field", "pylint", "migration", "@api.ondelete"
    Returns:
        Matching skill names with relevant context lines.
    """
    query_lower = query.lower()
    results: list[str] = []

    for skill_path, skill_dir in _all_skills():
        text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        lines = text.splitlines()
        snippets: list[str] = []

        for i, line in enumerate(lines):
            if query_lower in line.lower():
                start = max(0, i - 1)
                end = min(len(lines), i + 2)
                snippet = " … ".join(lines[start:end]).strip()
                snippets.append(f"  · {snippet[:120]}")
                if len(snippets) >= 3:
                    break

        if snippets:
            meta = _parse_frontmatter(text)
            name = meta.get("name") or skill_dir.name
            results.append(f"### `{skill_path}` — {name}")
            results.extend(snippets)

    # Also search inside references/ subdirectories
    for skill_path, skill_dir in _all_skills():
        ref_dir = skill_dir / "references"
        if not ref_dir.is_dir() or not ref_dir.resolve().is_relative_to(skill_dir.resolve()):
            continue
        for ref_file in sorted(ref_dir.glob("*.md")):
            if not ref_file.resolve().is_relative_to(ref_dir.resolve()):
                continue
            text = ref_file.read_text(encoding="utf-8")
            lines = text.splitlines()
            snippets: list[str] = []
            for i, line in enumerate(lines):
                if query_lower in line.lower():
                    start = max(0, i - 1)
                    end = min(len(lines), i + 2)
                    snippet = " … ".join(lines[start:end]).strip()
                    snippets.append(f"  · {snippet[:120]}")
                    if len(snippets) >= 2:
                        break
            if snippets:
                ref_label = f"{skill_path}/references/{ref_file.name}"
                results.append(f"### `{ref_label}`")
                results.extend(snippets)

    if not results:
        return f"No skills found matching '{query}'."

    return f"Skills matching '{query}':\n" + "\n".join(results)


def _rank_skills(task: str, limit: int) -> list[dict]:
    query = normalize(task)
    # Permit common articles between verb and noun without fuzzy matches.
    intent = re.sub(r"\b(un|una|el|la|a|an|the)\s+", "", query)
    scores: dict[str, int] = {}
    for keywords, paths in _INTENT_MAP:
        for keyword in keywords:
            term = normalize(keyword)
            if re.search(r"\b" + re.escape(term) + r"\b", intent):
                for path in paths:
                    scores[path] = scores.get(path, 0) + (5 if " " in term else 3)
    if re.search(r"\b(debug|debugging|depurar|depuracion|traceback|deadlock|fallo intermitente|error de acceso)\b", query):
        scores["devops/odoo_debugging"] = 8
    terms = set(re.findall(r"[a-z0-9_]+", query)) - {
        "para", "como", "quiero", "crear", "necesito", "odoo", "with", "from",
        "the", "and", "una", "los", "las", "del", "que", "por", "con", "error",
        "modulo", "module", "python", "xml",
    }
    results = []
    for path, folder in _all_skills():
        meta = _parse_frontmatter((folder / "SKILL.md").read_text(encoding="utf-8"))
        tokens = set(re.findall(r"[a-z0-9_]+", normalize(meta.get("description", "") + " " + path.replace("_", " "))))
        score = scores.get(path, 0) + min(2, len({t for t in terms & tokens if len(t) > 2}))
        if score:
            results.append((score, {"path": path, "description": meta.get("description", "")[:200]}))
    results.sort(key=lambda item: (-item[0], item[1]["path"]))
    return [item for _, item in results[:limit]]


def find_skill_for_task(task: str, odoo_version: str = "", limit: int = 5) -> str:
    """Rank skills for a concrete Odoo task in Spanish or English. Limit 1–10."""
    if not 1 <= limit <= 10:
        return "ERROR: limit must be between 1 and 10"
    try:
        version = version_profile(odoo_version)["version"] if odoo_version else ""
    except ValueError as exc:
        return f"ERROR: {exc}"
    results = _rank_skills(task, limit)
    if not results:
        return "No direct skill match. Try search_skills with a model, feature or symptom."
    return "\n".join([
        f"Skills for Odoo {version or 'series to confirm'}",
        *(f"- `{item['path']}` — {item['description']}" for item in results),
        "Use read_skill(path, odoo_version=...) for the relevant skills.",
    ])


def get_odoo_rules(topic: str = "") -> str:
    """Read the curated development rules by topic, or all topics."""
    return review_text(topic, 1, "Odoo development rules")


def get_code_examples(skill_directory: str, concept: str = "", odoo_version: str = "") -> str:
    """Return only current source-reviewed examples for an explicit Odoo 15–20.0 series.

    Examples are integration fragments, not runtime-tested modules. Unmarked,
    changed or incompatible snippets are withheld. Sources and prerequisites
    accompany each example. concept filters code text (optional).
    """
    if not odoo_version:
        return "ERROR: odoo_version is required, e.g. 18.0; do not infer compatibility."
    skill_file = _resolve_skill(skill_directory)
    if skill_file is None:
        return f"ERROR: skill '{skill_directory}' not found."
    try:
        return examples(skill_file.parent, odoo_version, concept)
    except ValueError as exc:
        return f"ERROR: {exc}"


def get_skill_status(skill_directory: str) -> str:
    """Inspect review hashes, source URLs and runtime-validation limits for a skill."""
    skill_file = _resolve_skill(skill_directory)
    if skill_file is None:
        return f"ERROR: skill '{skill_directory}' not found."
    return json.dumps([document_status(p, skill_file.parent)
                       for p in documents(skill_file.parent)], ensure_ascii=False, indent=2)


def check_version_compatibility(
    feature: str,
    from_version: str,
    to_version: str = "",
) -> str:
    """
    Check if a feature, API or pattern is compatible with the given Odoo version(s).

    Uses a small curated version matrix. Unlisted features return an explicit
    unknown status requiring target-source verification.

    Args:
        feature: What you want to check (e.g. "attrs", "SavepointCase",
                 "name_get", "OWL", "Form import", "read_group").
        from_version: Source/current version as string (e.g. "15", "16", "17").
        to_version: Target version if upgrading (e.g. "17", "18"). Leave empty
                    to check only the from_version.
    Returns:
        Compatibility notes and migration guidance from the skills knowledge base.
    """
    try:
        return json.dumps(compatibility(feature, [from_version] + ([to_version] if to_version else [])), indent=2)
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def get_audit_checklist(area: str = "") -> str:
    """Read an audit checklist, e.g. security, docker or ci/cd. Does not approve a release."""
    return review_text(area, 2, "Odoo audit checklist")


def _matching_sections(text: str, section: str) -> list[str]:
    lines = text.splitlines()
    headings = []
    fence = None
    for index, line in enumerate(lines):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if marker:
            if fence is None:
                fence = marker[1]
            elif marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
            continue
        if fence is None:
            heading = re.match(r"^(#{1,6})\s+(.+)", line)
            if heading:
                headings.append((index, len(heading[1]), normalize(heading[2])))
    result = []
    consumed = 0
    for position, (start, level, title) in enumerate(headings):
        if start < consumed or section not in title:
            continue
        end = next((i for i, depth, _ in headings[position + 1:] if depth <= level), len(lines))
        result.append("\n".join(lines[start:end]).strip())
        consumed = end
    return result


def get_skill_section(skill_directory: str, section: str, odoo_version: str = "") -> str:
    """Find a heading in SKILL.md and its references. Filter code by target series."""
    skill_file = _resolve_skill(skill_directory)
    if skill_file is None:
        return f"ERROR: skill '{skill_directory}' not found."
    key = normalize(section.strip())
    if not key:
        return "ERROR: Supply a section heading or phrase."
    results = []
    try:
        for doc in documents(skill_file.parent):
            text = read_document(doc, skill_file.parent, odoo_version)
            matches = _matching_sections(text, key)
            if matches:
                status = document_status(doc, skill_file.parent)
                results.append("Evidence: " + json.dumps(status, ensure_ascii=False) + "\n"
                               + "\n\n".join(matches))
    except ValueError as exc:
        return f"ERROR: {exc}"
    return "\n\n".join(results) or f"No section matching '{section}' found in '{skill_directory}'."


def detect_odoo_version(manifest_path: str = "") -> str:
    """Read an addon directory/manifest or Odoo checkout/release.py without importing it."""
    import ast

    try:
        if not manifest_path.strip():
            raise ValueError("Provide an addon directory, __manifest__.py or Odoo checkout.")
        path = Path(manifest_path).expanduser().resolve()
        if path.is_dir():
            release = path / "odoo/release.py"
            path = release if release.is_file() else path / "__manifest__.py"
        if path.name == "release.py" and path.parent.name == "odoo":
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for statement in tree.body:
                if not isinstance(statement, ast.Assign) or not isinstance(statement.value, ast.Tuple):
                    continue
                if not any(isinstance(target, ast.Name) and target.id == "version_info" for target in statement.targets):
                    continue
                elements = statement.value.elts[:2]
                if len(elements) == 2 and all(isinstance(node, ast.Constant) and type(node.value) is int for node in elements):
                    result = version_profile(f"{elements[0].value}.{elements[1].value}")
                    result.update(release_file=str(path), evidence="checkout source; confirm running server version")
                    return json.dumps(result, indent=2)
            raise ValueError("No literal series found in odoo/release.py.")
        if path.name != "__manifest__.py" or not path.is_file():
            raise ValueError("Provide an addon directory, __manifest__.py or Odoo checkout.")
        manifest = ast.literal_eval(path.read_text(encoding="utf-8"))
        version = manifest.get("version") if isinstance(manifest, dict) else None
        if not isinstance(version, str) or not re.match(r"^\d+\.0(?:\.|$)", version):
            raise ValueError("Manifest has no explicit Odoo series; confirm running server version.")
        result = version_profile(".".join(version.split(".")[:2]))
        result.update(manifest_file=str(path), evidence="addon manifest hint; confirm server version")
        return json.dumps(result, indent=2)
    except (OSError, ValueError, SyntaxError, TypeError) as exc:
        return json.dumps({"error": str(exc), "version": None})


def get_infrastructure_baseline(
    postgres_ram_mib: int = 0, postgres_cpus: float = 0, peak_queries: int = 0,
    query_budget_mib: int = 0, work_mem_units_per_query: int = 0,
    odoo_ram_mib: int = 0, odoo_http_cpus: float = 0,
    worker_peak_mib: int = 0, odoo_reserved_mib: int = 0,
) -> str:
    """Estimate PostgreSQL 17/Odoo Linux staging settings from effective budgets.

    Zero means unknown. Use memory available to each service, not host totals.
    query_budget_mib is memory left for query nodes after buffers, base processes,
    maintenance, cache and reserve. work_mem_units_per_query counts simultaneous
    sorts and weighted hashes across participating processes. odoo_http_cpus is
    CPU available to HTTP; odoo_reserved_mib covers non-HTTP processes and margin.
    No server access or configuration changes.
    """
    try:
        result = infrastructure_baseline(
            postgres_ram_mib, postgres_cpus, peak_queries, query_budget_mib,
            work_mem_units_per_query, odoo_ram_mib, odoo_http_cpus,
            worker_peak_mib, odoo_reserved_mib,
        )
    except ValueError as exc:
        result = {"error": str(exc)}
    return json.dumps(result, ensure_ascii=False, indent=2)


def get_bigdata_decision(record_count: int = 0, operation: str = "write") -> str:
    """
    Return the recommended approach based on expected record volume.

    Uses operation semantics first; table size is context, not a SQL threshold.

    Args:
        record_count: Expected records in the main table after 1 year
        operation: Type of operation - 'write', 'read', 'aggregate', 'search',
                   'batch', 'report' (default: 'write')
    Returns:
        JSON with: approach (ORM/batch/SQL/queue_job/materialized_view),
        recommended tools, anti-patterns to avoid, reasoning.
    """
    try:
        return json.dumps(workload_decision(record_count, operation), indent=2)
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def get_anti_patterns(area: str = "") -> str:
    """Read curated failure patterns and pointers to detailed references."""
    return review_text(area, 3, "Odoo anti-patterns")


def find_existing_addons(task: str, odoo_version: str = "") -> str:
    """Find curated native and OCA addon candidates and an upstream search plan.

    Use before building a new addon. A candidate requires an installable manifest
    snapshot for the exact series. Confirm functional fit and installation locally.
    This lookup is offline and does not establish that an addon is absent.
    """
    try:
        result = find_addons(_addon_catalog_path(), task, odoo_version)
    except (OSError, ValueError) as exc:
        result = {"error": str(exc)}
    return json.dumps(result, ensure_ascii=False, indent=2)


def get_debugging_plan(symptom: str, odoo_version: str = "") -> str:
    """Route an Odoo symptom to evidence collection and regression references."""
    try:
        profile = version_profile(odoo_version) if odoo_version else None
    except ValueError as exc:
        return json.dumps({"error": str(exc)})
    if not symptom.strip():
        return json.dumps({"error": "Describe the observed failure or regression"})
    symptom_text = normalize(symptom)
    references = ["triage.md"]
    for terms, reference in (
        (r"deadlock|40001|40p01|25p02|23505|locks?|bloqueos?|cron|jobs?|retry|retries|reintentos?|cache|flush", "transactions-jobs.md"),
        (r"lento|lenta|latencia|slow|rendimiento|performance|memoria|memory|memoryerror|oom|n\+1|timeout|exportacion|export", "performance.md"),
    ):
        if re.search(r"\b(?:" + terms + r")\b", symptom_text):
            references.append(reference)
    references.extend(["regression.md", "evidence-template.md"])
    related = []
    if re.search(r"\b(docker|compose|contenedores?|container|postgresql|oom|502|websocket)\b", symptom_text):
        related.append({"skill": "devops/odoo_infrastructure", "reference": "docker-deployment.md"})
    if re.search(r"\b(regresi\w+|cambios?|cambie|impacto|otro modulo|reporte|qweb|upgrade|downstream)\b", symptom_text):
        related.append({"skill": "business/odoo_module_interaction", "reference": "change-impact.md"})
    return json.dumps({
        "symptom": symptom, "series": profile["version"] if profile else None,
        "status": "triage_required",
        "case_checks": case_checks(symptom, profile),
        "experiment": {
            "control": "Comparar un caso fallido y uno sano variando una sola condición en una copia aislada.",
            "disproof": "Predecir qué observación descartaría la causa propuesta y registrar el resultado real.",
            "stop": "Si no se reproduce, registrar el límite y la siguiente medición. No afirmar que se corrigió.",
        },
        "skill": "devops/odoo_debugging", "references": references, "related_references": related,
        "first_evidence": [
            "Exact deployed commits and addons; Odoo edition and PostgreSQL version",
            "Expected versus actual behavior, entrypoint and first causal exception",
            "Reproduction with effective user, companies, relevant context and isolated data",
        ],
        "completion_evidence": [
            "Hypothesis checked against actual source and a discriminating reproduction",
            "Regression test fails before and passes after, or document concrete blockers",
            "Verify relevant authorization, concurrency, load and install/upgrade behavior",
        ],
    }, ensure_ascii=False, indent=2)


def get_addon_template(odoo_version: str, name: str = "example_items", filename: str = "") -> str:
    """List scaffold files for a series, or return one exact file. No files are written."""
    try:
        files = addon_files(name, odoo_version)
        if filename and filename not in files:
            raise ValueError("Select a filename from get_addon_template with filename omitted.")
        data = {"addon": name, "runtime_validation": "not-run"}
        if filename:
            data.update(file=filename, content=files[filename])
        else:
            data["files"] = list(files)
        return json.dumps(data, ensure_ascii=False)
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def validate_addon(addon_path: str, odoo_version: str) -> str:
    """Inspect a local addon manifest, Python, XML, ACL CSV and version rules without running Odoo."""
    try:
        result = engine.read("validate-addon", addon_path, odoo_version)
    except (OSError, ValueError) as exc:
        result = {"error": str(exc)}
    return json.dumps(result, ensure_ascii=False)


def new_module_workflow(task: str, odoo_version: str) -> str:
    """Guide a new addon from requirements to UX and version-specific checks."""
    return (
        f"Design an Odoo {odoo_version} addon for this requirement: {task}\n"
        "Read get_development_blueprint and compare native/OCA reuse. Define the operator, "
        "menu-to-result task and relevant permissions. Read views/odoo_user_experience. "
        "Use get_addon_template for a versioned starting point only when a new module is needed. "
        "Offer get_workflow and list_odoo_sources before installation. Run verify_odoo_api, get_module_risk "
        "and validate_addon. After editing, run review_odoo_change against the starting revision. "
        "Test installation and upgrade in the target Odoo. Report unresolved references, affected consumers "
        "and tests actually run. Leave approval to a protected pipeline."
    )


def get_development_blueprint(task: str, odoo_version: str = "", record_count: int = 0,
                              operation: str = "read", view_type: str = "", widget: str = "",
                              field_type: str = "", include_stages: bool = False, choice: str = "", steps: str = "") -> str:
    """Plan a native extension. Set include_stages for TDD, acceptance and evidence per step. Select UX via view_type, widget and field_type."""
    try:
        profile = version_profile(odoo_version) if odoo_version else None
        decision = workload_decision(record_count, operation)
        reuse = find_addons(_addon_catalog_path(), task, odoo_version)
        ux = experience_plan(task, decision["operation"], profile, view=view_type, widget=widget, field_type=field_type)
        flow = workflow(task, choice=choice, steps=steps, count=record_count)
    except (OSError, ValueError) as exc:
        return json.dumps({"error": str(exc)})
    candidate_keys = ("addon", "repository", "manifest", "version", "purpose", "integration_test")
    reuse["candidates"] = [{key: item[key] for key in candidate_keys if key in item}
                           for item in reuse["candidates"][:3]]
    return json.dumps({
        "task": task, "version": profile,
        "workflow": flow,
        **({"engineering": engineering_plan(task, odoo_version, flow, record_count)} if include_stages else {}),
        "case_checks": case_checks(task, profile),
        "challenge": deliberation(task, flow["workflow"], decision["operation"], record_count),
        "reuse_review": reuse,
        "after_change": "Run odoo-dev preflight against the starting commit or review_odoo_change with the previous tree. Report evidence and blockers.",
        "review_evidence": {
            "architecture": "Document functional gap, what is reused, model ownership and extension contracts.",
            "database": "Confirm volumes, constraints, transaction and query costs; measure a representative operation before tuning.",
            "quality": "Use get_change_impact or odoo-dev impact across addons. Test affected reports, install and upgrade in target Odoo and record results.",
            "engineering": "Verify manifest dependency resolution, native workflows, permissions, and version-specific APIs.",
        },
        "release_status": "requires_project_validation",
        "deployment": "Block deployment until the CI/CD security audit passes for this artifact and environment. See get_audit_checklist('ci/cd').",
        "missing_context": ([] if profile else ["Confirm target Odoo server series"])
                           + ([] if record_count else ["Estimate table size and rows touched; measure before tuning"]),
        "extension_order": ["Reuse native feature or compatible installed/OCA addon",
                            "Configuration, fields, inherited XML views and actions",
                            "Dedicated business/report model with explicit dependencies",
                            "Existing extension hook; minimal super() override only if necessary"],
        "required_reading": ["core/odoo_native_extension", "core/odoo_version_knowledge", "views/odoo_user_experience"],
        "reuse_reference": "core/odoo_native_extension/references/reuse.md",
        "task_skills": _rank_skills(task, 5),
        "experience": ux,
        "scaffold": {"tool": "get_addon_template", "files": addon_file_paths(odoo_version)} if profile else None,
        "workload": decision,
        "deliverables": ["Model ownership and dependency map", "ACLs and company/record rules",
                         "Native menus, actions, views and report entrypoints",
                         "Install/upgrade validation and behavior tests",
                         "For heavy work: bounded batches, restart strategy, measurements"],
        "acceptance": ["No core edits or copied core methods", "Business invariants preserved",
                       "Unauthorized users and cross-company access tested",
                       "Install and upgrade on the exact supported Odoo series",
                       "Repeated jobs do not duplicate effects; reports reconcile with source data"],
    }, ensure_ascii=False, indent=2)


def get_case_template(title: str, odoo_version: str) -> str:
    """Return an anonymized case template for review; does not write or promote knowledge."""
    from .wiki import case_template
    try:
        return json.dumps(case_template(title, odoo_version), ensure_ascii=False, indent=2)
    except ValueError as exc:
        return json.dumps({"error": str(exc)})


def inspect_project(project_path: str, full: bool = False, odoo_version: str = "", graph_target: str = "",
                    graph_depth: int = 2) -> str:
    """Inventory local addons. Provide graph_target and odoo_version for a bounded reverse dependency map."""
    if graph_target:
        try:
            return json.dumps(engine.read("graph", project_path, odoo_version,
                                          symbol=graph_target, depth=graph_depth), ensure_ascii=False)
        except (OSError, ValueError, SyntaxError, RecursionError):
            return json.dumps({"error": "Check symbol, graph depth, series and local addon sources."})
    return json.dumps(engine.read("inspect", project_path, full=full), ensure_ascii=False)


def review_project(project_path: str, odoo_version: str) -> str:
    """Audit local addons including defensive Python and ACL checks. Static checks cannot certify deployment."""
    return json.dumps(engine.read("review", project_path, odoo_version), ensure_ascii=False)


def get_change_impact(project_path: str, previous_path: str, odoo_version: str, strict: bool = False) -> str:
    """Compare two local addon trees for downstream regressions. Never runs Git, Docker or addons."""
    try:
        result = engine.read("impact", project_path, odoo_version, before=previous_path, strict=strict)
    except (OSError, ValueError) as exc:
        result = {"error": str(exc)}
    return json.dumps(result, ensure_ascii=False)


def get_workflow(task: str = "", choice: str = "", steps: str = "", record_count: int = 0) -> str:
    """Show common flows, recommend one and accept a user choice and comma-separated steps."""
    return json.dumps(workflow(task, choice, steps, record_count), ensure_ascii=False)


def list_odoo_sources(folder: str = "", odoo_version: str = "") -> str:
    """Check registered sources or discover local releases in a supplied folder. Never downloads code."""
    from .sources import list_sources
    return json.dumps(list_sources(folder, odoo_version), ensure_ascii=False)


def verify_odoo_api(odoo_version: str, project_path: str = "", source: str = "", model: str = "",
                    methods: str = "", fields: str = "", addons: str = "", previous_version: str = "",
                    previous_source: str = "", previous_path: str = "") -> str:
    """Check project usages or a model and comma-separated members against local source. Compare two series."""
    def names(text):
        return [v.strip() for v in text.split(",") if v.strip()]
    try:
        result = engine.read("verify", odoo_version, source=source, project=project_path, model=model, methods=names(methods),
                        fields=names(fields), addons=names(addons), previous_version=previous_version,
                        previous_source=previous_source, before=previous_path)
    except (ValueError, OSError, TypeError) as exc:
        result = {"error": str(exc)}
    return json.dumps(result, ensure_ascii=False)


def get_module_risk(project_path: str, odoo_version: str, record_count: int = 0, previous_path: str = "",
                    previous_version: str = "", strict: bool = False) -> str:
    """Assess database, filestore, volume and access risks. Return mitigation steps without running code."""
    return json.dumps(engine.read("risk", project_path, odoo_version, count=record_count, before=previous_path,
                                  previous_version=previous_version, strict=strict), ensure_ascii=False)


def review_odoo_change(project_path: str, odoo_version: str = "", previous_path: str = "", source: str = "",
                       previous_version: str = "", previous_source: str = "", record_count: int = 0,
                       workflow_name: str = "", include_analysis: bool = False) -> str:
    """Review local sources and return prioritised actions by skill. include_analysis adds stages, graph counts and static test discovery. Never deploy."""
    try:
        result = engine.read("assess", project_path, odoo_version, source=source, before=previous_path,
                             previous_version=previous_version, previous_source=previous_source,
                             count=record_count, choice=workflow_name, detailed=include_analysis)
    except (ValueError, TypeError, OSError, SyntaxError, RecursionError) as exc:
        result = {"error": str(exc), "ok": False, "release_status": "blocked"}
    return json.dumps(result, ensure_ascii=False)


def check_odoo_workspace(project_path: str) -> str:
    """Check a local workspace, source, edition and addon paths. Never write, run Odoo or query PostgreSQL."""
    try:
        result = engine.read("workspace-check", project_path)
    except (ValueError, OSError, TypeError, SyntaxError, RecursionError) as exc:
        result = {"error": str(exc)}
    return json.dumps(result, ensure_ascii=False)


from .core.dispatcher import dispatch as _core_dispatch
from .core.ops_daily import build_default_registry as _build_core_registry
import functools
import inspect


def _project_readonly_tool(registry, op):
    sig = inspect.signature(op.handler, eval_str=True)
    public_params = [p for name, p in sig.parameters.items() if name not in op.local_only]

    @functools.wraps(op.handler)
    def tool_fn(**kwargs) -> str:
        try:
            res = _core_dispatch(registry, op.name, kwargs, readonly=True)
            payload = res.to_dict()
        except (ValueError, TypeError, OSError, PermissionError, SyntaxError, RecursionError) as exc:
            payload = {"error": str(exc), "ok": False, "status": "error"}
        return json.dumps(payload, ensure_ascii=False)

    tool_fn.__signature__ = inspect.Signature(public_params, return_annotation=str)  # type: ignore[attr-defined]
    tool_fn.__annotations__ = {p.name: p.annotation for p in public_params}
    tool_fn.__annotations__["return"] = str
    tool_fn.__name__ = op.mcp_name or f"odoo_{op.name}"
    tool_fn.__doc__ = op.help or op.handler.__doc__
    if hasattr(tool_fn, "__wrapped__"):
        del tool_fn.__wrapped__
    return tool_fn


_CORE_REGISTRY = _build_core_registry()
_CORE_MCP_TOOLS = {
    (op.mcp_name or f"odoo_{op.name}"): _project_readonly_tool(_CORE_REGISTRY, op)
    for op in _CORE_REGISTRY.mcp_operations()
}
globals().update(_CORE_MCP_TOOLS)


# Public read-only operations. Only these names can be called through a transport.
OPERATIONS = {
    **{fn.__name__: fn for fn in (
        list_skills,
        read_skill,
        read_skill_reference,
        list_skill_references,
        search_skills,
        find_skill_for_task,
        get_odoo_rules,
        get_code_examples,
        get_skill_status,
        check_version_compatibility,
        get_audit_checklist,
        get_skill_section,
        detect_odoo_version,
        get_infrastructure_baseline,
        get_bigdata_decision,
        get_anti_patterns,
        find_existing_addons,
        get_debugging_plan,
        get_addon_template,
        validate_addon,
        get_development_blueprint,
        get_case_template,
        inspect_project,
        review_project,
        get_change_impact,
        get_workflow,
        list_odoo_sources,
        check_odoo_workspace,
        review_odoo_change,
        verify_odoo_api,
        get_module_risk,
    )},
    **_CORE_MCP_TOOLS,
}
