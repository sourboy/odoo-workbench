---
name: Odoo Review & Audit Workflow
description: >
  Review or audit an existing Odoo module. Use when asked to review code,
  audit a module, inspect technical debt, evaluate security, performance,
  tests, upgrade readiness, regression risks, or overall Odoo quality.
version: "17.0+"
standard: OCA
---

# Odoo Review & Audit Workflow

Use `odoo-dev analyze PATH -v 19 --before PREVIOUS --json` for a cross-module review. Follow each
`actions[].skill` as needed. Reproduce the highest-priority case with a control and report the
observable outcome. Count discovered test files separately from executed tests. Never claim
approval from a graph, a test count or a static scan.

Use this skill when the task is to **analyze an existing module** and produce a
technically grounded review, not to scaffold a new feature from zero.

## Changes proposed by an AI

Follow the [developer review procedure](references/revision-de-cambios.md)
for a diff, pull request or pre-production review. Run `odoo-dev preflight`
against the actual base. Separate verified findings from plausible risks and
unverified assumptions. Local checks never authorize a deployment.

## Mandatory Protocol

1. **Confirm the running server series**; `__manifest__.py` is an addon version hint.
   Example: `17.0.1.0.0` → Odoo 17.0.
2. **Read this skill before reviewing**.
3. **Load companion skills as needed**:
   - `core/odoo_version_knowledge`
   - `core/odoo_best_practices`
   - `core/odoo_standards_compliance_plan`
   - `business/odoo_security_introduction`
   - `business/odoo_performance_patterns`
   - `devops/odoo_testing_core`
   - `core/odoo_linting_cicd` and `devops/odoo_infrastructure` for release reviews
   - `views/odoo_views_basic` and `views/odoo_ui_navigation` for XML
   - `views/odoo_owl_frontend` if JS / OWL exists
4. **Review in this order**:
   Manifest → Models → Security → Views / Menus → Data / Cron / Reports → Tests → Performance → Upgrade risks.
5. **Report findings first**, ordered by severity.
6. If the request is an **audit**, **readiness check**, **standards review**,
   or **compliance review**, produce a **mandatory remediation plan** for what
   is missing to meet standards.

## Review Categories

### 1. Manifest Review

Check:

- Version format is correct for the target series
- Dependencies are complete
- `data` order defines records before references
- Assets are declared when OWL / JS / SCSS is used
- License, category, installability, application flag make sense

### 2. Model Review

Check:

- Correct use of `_inherit` / `_name`
- `@api.model_create_multi` for `create()` overrides
- No deprecated APIs for the target version
- `ensure_one()` in single-record actions
- No `print()`, no `cr.commit()`, no broad `except: pass`
- Search-critical fields use indexes where justified
- Computed fields avoid N+1 patterns
- `related` + `store=True` is justified, not automatic

### 3. Security Review

Check:

- Every model has ACL coverage when needed
- No accidental global access from empty `group_id`
- Sensitive menus, fields and buttons are group-restricted
- Record rules exist where row-level isolation is needed
- No `sudo()` abuse without justification
- No hardcoded IDs where XML IDs should be used
- Multi-company behavior is explicit where applicable

### 4. Views & Navigation Review

Check:

- XML syntax matches target version (`invisible=...` in 17+, not `attrs=`)
- Menus are logically grouped and shallow
- Configuration menus come last (sequence 90+)
- No duplicated roots when extending an existing application is enough
- Button visibility and groups are coherent
- Search views and filters exist for common operational workflows

### 5. Tests Review

Check:

- Bug fixes include regression tests
- Security changes include ACL / record rule tests
- Tests do not depend on demo data
- `post_install` vs `at_install` tags are used intentionally
- Shared fixtures live in `tests/common.py` when appropriate

### 6. Performance Review

Check:

- `search_count()` instead of `len(search())`
- `read_group()` for aggregations
- Batching for mass creates / writes
- Prefetch and mapped/filter patterns are reasonable
- Cron jobs process in batches and log failures correctly

### 7. Upgrade Readiness

Check:

- No legacy APIs from removed versions
- OWL code follows the correct generation for the target version
- XML and manifest conventions align with the target series
- No brittle XPath replacements where smaller inheritance is enough

### 8. Deployment Security

For a deployment decision, apply the [mandatory release audit](../odoo_linting_cicd/references/security-gates.md).
Report BLOCKED until checks for the actual candidate and environment pass.
Include the commit, image digest, target, test counts, authorization evidence
and restore results. A scorecard alone cannot approve deployment.

## Output Format

Use this reporting structure:

1. **Findings** — ordered by severity, each with file reference and impact
2. **Standards scorecard** — short compliance status by area
3. **Compliance gap plan** — prioritized P0 / P1 / P2 actions to reach standards
4. **Open questions / assumptions** — only if needed
5. **Secondary summary** — short, high level

If no actionable findings exist, say so explicitly and mention residual risks
or testing gaps.

For explicit audits, do **not** stop at “looks good” or a flat issue list.
State whether the module is ready, partially compliant, or not compliant, and
what is still required to meet the standard.

## Quick Triage Matrix

| Severity | Examples |
| :--- | :--- |
| Critical | Accidental overbroad ACLs, SQL injection, dangerous sudo abuse, broken migration path |
| High | Wrong business logic, broken record rules, incorrect compute/store design |
| Medium | Weak tests, duplicated menus, poor batching, inconsistent view security |
| Low | Naming, ordering, minor XML cleanliness, documentation drift |

## Companion Skills by Review Area

| Need | Read |
| :--- | :--- |
| Version-specific review | `core/odoo_version_knowledge` |
| Standards gap roadmap | `core/odoo_standards_compliance_plan` |
| Security audit | `business/odoo_security_introduction` |
| Menu / action audit | `views/odoo_ui_navigation` |
| Performance audit | `business/odoo_performance_patterns` |
| Test audit | `devops/odoo_testing_core` |
| OWL / JS audit | `views/odoo_owl_frontend` |
