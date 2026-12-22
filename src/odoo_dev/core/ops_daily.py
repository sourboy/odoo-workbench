"""Unified daily operations (`check` and `ship`) declared once in the pure core Registry."""
from __future__ import annotations

from pathlib import Path

from .. import bundle
from ..project import review_project
from ..security_review import security_review
from ..style import style_review
from .contracts import Effect, Exit, Finding, ParamSpec, Result
from .registry import Registry


def _normalize_findings(source: str, raw: list[dict]) -> list[Finding]:
    items: list[Finding] = []
    for entry in raw:
        items.append(
            Finding(
                rule=str(entry.get("rule") or source),
                severity=str(entry.get("severity") or "warning"),
                file=str(entry.get("file") or entry.get("path") or ""),
                line=entry.get("line"),
                message=str(entry.get("message") or ""),
            )
        )
    return items


def check_project(
    path: str = ".",
    series: str = "",
    since: str = "",
    strict: bool = False,
) -> Result:
    """Revisa manifiestos, vistas XML, seguridad, estilo e impacto opcional en un solo paso."""
    root = Path(path).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"No existe la ruta del proyecto: {root}.")
    target_series = series or bundle.detect_series(root)
    if not target_series:
        raise ValueError("No se detectó la versión de Odoo. Indícala con --series 19 (o configura init . -v 19).")

    rev = review_project(root, target_series)
    sec = security_review(root, target_series)
    sty = style_review(root, target_series)

    findings = [
        *_normalize_findings("review", rev.get("findings", [])),
        *_normalize_findings("security", sec.get("findings", [])),
        *_normalize_findings("style", sty.get("findings", [])),
    ]

    impact_data = None
    not_run = ["tests en Odoo (Docker)", "auditoría runtime en staging"]
    if since:
        since_path = Path(since).expanduser()
        if since_path.exists():
            from ..impact import analyze_changes
            impact_data = analyze_changes(root, since_path.resolve(), target_series, strict=strict, run=False)
        else:
            from ..git_base import compare_git
            impact_data = compare_git(root, since, target_series, strict=strict, run=False)
        for msg in impact_data.get("errors", []):
            findings.append(Finding(rule="impact.error", severity="error", file=str(root.name), message=str(msg)))
        for msg in impact_data.get("warnings", []):
            findings.append(Finding(rule="impact.warning", severity="warning", file=str(root.name), message=str(msg)))
    else:
        not_run.append("análisis de impacto (usa --since HEAD o carpeta anterior)")

    error_count = sum(1 for f in findings if f.severity == "error")
    warn_count = sum(1 for f in findings if f.severity == "warning")
    blocked = error_count > 0 or (strict and warn_count > 0)

    addons_count = int(rev.get("addon_count") or rev.get("addons") or 0)
    if blocked:
        summary = f"Bloqueado · {error_count} error(es) y {warn_count} aviso(s) en Odoo {target_series}"
        next_step = f"Corrige los hallazgos y repite: odoo-workbench check {path}"
        status = "blocked"
        code = Exit.BLOCKED
    else:
        summary = f"Sin bloqueos estáticos · {warn_count} aviso(s) en Odoo {target_series}"
        next_step = f"odoo-workbench ship {path}"
        status = "ok"
        code = Exit.OK

    data = {
        "path": str(root),
        "series": target_series,
        "addons": addons_count,
        "errors": error_count,
        "warnings": warn_count,
        "strict": strict,
    }
    if impact_data is not None:
        data["impact_changes"] = sorted(impact_data.get("changes", {}).keys())

    return Result(
        status=status,
        summary=summary,
        findings=findings,
        data=data,
        not_run=not_run,
        next=next_step,
        exit_code=code,
    )


def ship_release(
    path: str = ".",
    series: str = "",
    profile: str = "",
    cpus: float = 0.0,
    ram_gb: float = 0.0,
    pg_ram_gb: float = 0.0,
    with_ci: bool = False,
    with_k8s: bool = False,
    output: str = "",
    strict: bool = False,
    force: bool = False,
    apply: bool = False,
) -> Result:
    """Prepara y exporta el paquete de producción Multi-stage (.tar.gz + .env) con vista previa segura."""
    root = Path(path).expanduser().resolve()
    if not root.exists():
        raise FileNotFoundError(f"No existe la ruta del proyecto: {root}.")

    exported = bundle.export_bundle(
        root,
        series,
        output=Path(output) if output else None,
        profile=profile or None,
        cpus=cpus if cpus > 0 else None,
        ram_gb=ram_gb if ram_gb > 0 else None,
        pg_ram_gb=pg_ram_gb if pg_ram_gb > 0 else None,
        with_ci=True if with_ci else None,
        with_k8s=True if with_k8s else None,
        strict=strict,
        force=force,
        dry_run=not apply,
    )

    warnings = [
        Finding(rule="ship.warning", severity="warning", file=exported["project"], message=w)
        for w in exported.get("warnings", [])
    ]
    not_run = [
        "build Docker en el servidor destino",
        "auditoría remota de digest con Trivy (ci/audit-release.sh)",
    ]

    if not apply:
        return Result(
            status="pending",
            summary=(
                f"Vista previa · {exported['project']} (Odoo {exported['series']} · perfil {exported['profile']}) · "
                f"{exported['addon_count']} módulo(s), nada escrito todavía"
            ),
            findings=warnings,
            data=exported,
            not_run=not_run,
            next=f"odoo-workbench ship {path} --apply" + (f" --output {output}" if output else ""),
            exit_code=Exit.OK,
        )

    return Result(
        status="ok",
        summary=(
            f"Paquete de producción exportado · {exported['project']} (Odoo {exported['series']} · "
            f"{exported['profile']} · Multi-stage + auto-upgrade SHA-256)"
        ),
        findings=warnings,
        data=exported,
        not_run=not_run,
        next=f"tar -xzf {exported['archive']} && ./deploy.sh init-secrets && ./deploy.sh build && ./deploy.sh up",
        exit_code=Exit.OK,
    )


def build_default_registry() -> Registry:
    """Build the canonical Registry with unified operations projected to CLI and MCP."""
    reg = Registry()
    reg.operation(
        "check",
        effect=Effect.READ,
        panel="Flujo diario",
        mcp=True,
        mcp_name="odoo_check",
        local_only=("since",),
        audience=("business", "junior", "mid", "senior"),
        params=(
            ParamSpec("path", kind="argument", help="Carpeta del proyecto o módulos (por defecto '.')."),
            ParamSpec("series", kind="option", short="-v", help="Serie de Odoo (se autodetecta si el proyecto la declara)."),
            ParamSpec("since", kind="option", help="Commit Git (ej. HEAD) o carpeta anterior para incluir impacto."),
            ParamSpec("strict", kind="option", help="Tratar avisos como bloqueos."),
        ),
        help="Revisa manifiestos, vistas XML, seguridad, estilo e impacto en un solo comando.",
    )(check_project)

    reg.operation(
        "ship",
        effect=Effect.RELEASE,
        panel="Flujo diario",
        mcp=False,
        audience=("junior", "mid", "senior"),
        params=(
            ParamSpec("path", kind="argument", help="Carpeta del proyecto (por defecto '.')."),
            ParamSpec("series", kind="option", short="-v", help="Serie de Odoo (autodetectada si existe)."),
            ParamSpec("profile", kind="option", help="Topología: docker, cloud o bigdata."),
            ParamSpec("cpus", kind="option", help="vCPU del servidor para dimensionamiento."),
            ParamSpec("ram_gb", kind="option", help="RAM en GiB del servidor para dimensionamiento."),
            ParamSpec("pg_ram_gb", kind="option", help="RAM en GiB de PostgreSQL separado."),
            ParamSpec("with_ci", kind="option", help="Incluir plantillas CI/CD con Trivy."),
            ParamSpec("with_k8s", kind="option", help="Incluir manifiestos Kubernetes endurecidos."),
            ParamSpec("output", kind="option", help="Carpeta o ruta destino del .tar.gz."),
            ParamSpec("strict", kind="option", help="Exigir modo estricto sin avisos."),
            ParamSpec("force", kind="option", help="Sobrescribir exportación existente."),
            ParamSpec("apply", kind="option", help="Escribir el paquete real (sin --apply muestra vista previa)."),
        ),
        help="Valida y exporta el paquete de producción Multi-stage (.tar.gz + .env) con vista previa por defecto.",
    )(ship_release)

    return reg
