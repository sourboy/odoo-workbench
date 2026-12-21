"""Explicit review topics; Markdown heading changes do not break these contracts."""
from .guidance import normalize

# Each area links back to the skill responsible for detailed guidance.
AREAS = {
    "manifest": ("core/odoo_new_application",
        "Declare direct dependencies and load data in reference order.",
        "Check manifest, imports, data paths and installation on a fresh database.",
        "Depending on a transitive addon or loading a menu before its action."),
    "models": ("models/odoo_orm_api",
        "Preserve the ORM and business workflow for operational writes.",
        "Check model ownership, invariants, batch behavior and override return values.",
        "Replacing native business actions with direct updates to state fields."),
    "security": ("business/odoo_security_introduction",
        "Define ACLs and record rules according to intended users and companies.",
        "Check access with authorized and unauthorized users and two companies.",
        "Using sudo to hide an AccessError or assuming SQL inherits record rules."),
    "views": ("views/odoo_user_experience",
        "Check inherited view arch and modifiers on the target series.",
        "Check XML IDs, action ordering, inheritance targets and effective view arch.",
        "Copying attrs or tree across version boundaries without checking the arch."),
    "testing": ("devops/odoo_testing_core",
        "Distinguish static checks from tests run inside Odoo.",
        "Run the test by addon tag and verify that Odoo discovered and ran it.",
        "Using a superuser test as the only evidence of correct access."),
    "performance": ("business/odoo_bigdata_patterns/references/anti-patterns.md",
        "Measure representative operations before tuning or changing storage.",
        "Measure queries, latency, memory and rows touched under relevant concurrency.",
        "Loading an entire history into a recordset or using SQL solely due to row count."),
    "sql": ("models/odoo_sql_views/references/anti-patterns.md",
        "Use parameterized SQL and explicitly authorize the output.",
        "Check row grain, stable identity and company/currency filters; reconcile totals.",
        "Assuming a SQL view materializes results or inherits source model ACLs."),
    "infrastructure": ("devops/odoo_infrastructure/references/deployment-security.md",
        "Limit public traffic to intended endpoints and restrict Docker daemon control.",
        "Verify effective listeners, container isolation, Odoo database manager, secrets and a restore. Require the CI/CD security audit before deployment.",
        "Assuming a published Docker port is blocked by the host firewall or treating a read-only Docker socket as a read-only API."),
    "cicd": ("core/odoo_linting_cicd/references/security-gates.md",
        "Block deployment until mandatory audits pass on the exact candidate and target configuration.",
        "Require successful code, dependency, secret, image, runtime-policy and Odoo access tests. Reject missing, stale, skipped or failed evidence.",
        "Promoting a mutable tag, rebuilding after approval, or ignoring a scanner failure."),
    "migration": ("devops/odoo_migrations",
        "Verify modified APIs on both series and exercise upgrade with existing records.",
        "Test database restore, migration and post-upgrade workflow in a disposable environment.",
        "Equating a fresh install with a successful upgrade."),
}

ALIASES = {
    "seguridad": "security", "orm": "models", "model": "models", "modelo": "models",
    "campos": "models", "fields": "models", "vistas": "views", "xml": "views",
    "tests": "testing", "pruebas": "testing", "test": "testing", "rendimiento": "performance",
    "infraestructura": "infrastructure", "linux": "infrastructure", "docker": "infrastructure",
    "ci": "cicd", "cd": "cicd", "ci/cd": "cicd", "ci-cd": "cicd", "devsecops": "cicd",
    "pipeline": "cicd", "deploy": "cicd", "deployment": "cicd", "desplegar": "cicd",
    "despliegue": "cicd", "produccion": "cicd", "devops": "cicd", "release": "cicd",
    "migracion": "migration", "upgrade": "migration", "manifesto": "manifest",
}


def review_text(area: str, column: int, title: str) -> str:
    key = normalize(area.strip())
    key = ALIASES.get(key, key)
    if key in ("", "all", "todos"):
        keys = AREAS
    elif key in AREAS:
        keys = (key,)
    else:
        return f"ERROR: Unknown area '{area}'. Use all or one of: {', '.join(AREAS)}"
    content = f"# {title}\n" + "\n".join(
        f"- **{k}** — {AREAS[k][column]} See `{AREAS[k][0]}`." for k in keys
    )
    if key in {"cicd", "infrastructure"} and column == 2:
        content += (
            "\n- PR: isolated runner, no deploy credentials. Scan secrets, SAST and dependencies."
            "\n- Odoo: fresh install, upgrade and nonzero tests, including denied access across companies."
            "\n- Before staging: block secrets, HIGH/CRITICAL, unsafe runtime or wrong image digest."
            "\n- Before production: recheck the exact digest and configuration, staging results,"
            " backup/restore and protected approval. No evidence means BLOCKED."
            "\n- This checklist does not run an audit. Read `core/odoo_linting_cicd/references/security-gates.md`."
        )
    return content
