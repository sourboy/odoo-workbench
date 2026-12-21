---
name: Odoo Standards Compliance Plan
description: >
  Convert an audit or review into a concrete compliance roadmap: scorecard,
  missing standards, prioritized remediation plan, and exit criteria.
version: "17.0+"
standard: OCA
---

# Odoo Standards Compliance Plan

Use this skill when the user asks:

- what is missing to meet standards
- whether a module is ready or not
- for an audit plan or remediation roadmap
- how to close gaps after a review

## Mandatory Protocol

1. **Detect the target Odoo version first**.
2. Read `core/odoo_review_audit` before building the plan.
3. Read `core/odoo_best_practices` and `core/odoo_version_knowledge`.
4. Convert each finding into a concrete remediation action.
5. Do not stop at findings: always produce a plan when the task is an audit,
   compliance check, standards gap analysis, or readiness assessment.

## Standards Areas to Score

Score each area with:

- `0` = non-compliant
- `1` = partial
- `2` = compliant

Areas:

1. Manifest and module structure
2. Models and ORM patterns
3. Security (ACL, groups, rules, sudo discipline)
4. Views, menus, XML conventions
5. Frontend / OWL / assets
6. Tests and regression coverage
7. Performance and batching
8. Upgrade readiness / version compatibility
9. CI, linting, documentation

## Readiness Status

A score is descriptive, not a production gate. Any unresolved security, integrity,
version-compatibility or migration blocker means NOT READY regardless of average.
State which checks ran, which did not, and concrete exit criteria. Do not infer
production readiness from 85% coverage or a successful MCP catalog test.

## Required Output Format

### 1. Executive Status

- Target version
- Overall readiness status
- Main blockers preventing compliance

### 2. Standards Scorecard

| Area | Score | Status | Main Gap |
| :--- | :--- | :--- | :--- |
| Security | 0/2 | Non-compliant | Missing ACLs |

### 3. Gap Register

| Priority | Area | Missing Standard | Evidence | Required Fix |
| :--- | :--- | :--- | :--- | :--- |
| P0 | Security | Every business model needs ACL coverage | `security/ir.model.access.csv` incomplete | Add explicit ACL rows and access tests |

### 4. Compliance Plan

Split actions by priority:

- **P0 Must Fix** — blockers for security, data integrity, version compatibility
- **P1 Should Fix** — correctness, tests, maintainability, upgrade safety
- **P2 Nice to Have** — cleanup, docs, structure improvements

Each action should include:

- concrete outcome
- likely files to touch
- required tests or validations
- dependency order when relevant

### 5. Exit Criteria

Define what must be true before saying the module meets standards:

- All business models have explicit ACL strategy
- No deprecated patterns for the target version
- Critical flows have regression tests
- XML/view patterns match target version
- No unresolved P0 items remain

## Planning Rules

- Group fixes by architectural area, not by random file order.
- Security before views.
- Version blockers before cleanup.
- Tests must accompany bug/security/performance fixes.
- If the code is already strong, produce a short residual-gap plan only.

## Example Plan Items

- Add missing ACLs and manager/user groups for `my.model`
- Replace legacy XML `attrs` with direct attributes for 17.0+
- Add regression tests for confirm/cancel flow
- Refactor computed field to avoid N+1 reads
- Add migration notes for renamed fields

## Use Together With

- `core/odoo_review_audit`
- `core/odoo_best_practices`
- `core/odoo_version_knowledge`
- `devops/odoo_testing_core`