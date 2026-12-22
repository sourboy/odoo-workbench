"""Production release bundle exporter (.tar.gz + .env.production.example).

Packages clean Odoo addons and hardened Multi-stage Docker / Cloud / BigData
deployment artifacts without modifying the source project, without using `sed`,
and without baking secrets into Docker image layers.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version as _pkg_version
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from tempfile import NamedTemporaryFile

from .addon_validation import validate_addon
from .bundle_templates import (
    repo_archive_subpath,
    render_audit_release_sh,
    render_ci_github_workflow,
    render_ci_gitlab,
    render_compose_prod,
    render_deploy_sh,
    render_dockerfile,
    render_dockerignore,
    render_entrypoint_py,
    render_env_template,
    render_k8s_manifests,
    render_pg_tuning_conf,
    render_readme_deploy,
)
from .guidance import major_version
from .inventory import manifest as read_manifest
from .project_profile import load_profile
from .security_review import security_review
from .sizing import infrastructure_baseline
from .stack import (
    DIGEST_RE,
    STACK_FILE,
    _discover_repositories,
    _git_info,
    _load_stack,
    _safe_rel,
    _scan_addons_in_repo,
    _validate_image,
)

PROFILES = ("docker", "cloud", "bigdata")
DEPLOY_CONFIG_FILE = ".odoo-dev-deploy.json"
SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
DB_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,62}$")
HOST_RE = re.compile(r"^[A-Za-z0-9._:-]{1,253}$")
URL_CREDS_RE = re.compile(r"https?://[^/\s:@]+:[^/\s@]+@", re.I)
PINNED_SHA_RE = re.compile(r"@[0-9a-f]{40}\b", re.I)
DOCKER_ODOO_SERIES_RE = re.compile(r"\bodoo:(1[5-9]|20)\.0\b")

ALLOWED_DEPLOY_CONFIG_KEYS = frozenset({
    "profile",
    "cpus",
    "ram_gb",
    "pg_ram_gb",
    "local_db",
    "db_name",
    "db_host",
    "http_port",
    "gevent_port",
    "with_ci",
    "with_k8s",
})

EXCLUDED_DIRS = frozenset({
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "venv",
    "node_modules",
    ".secrets",
    "backups",
    "logs",
    ".claude",
    ".codex",
    ".vscode",
    ".cursor",
})

EXCLUDED_FILES = frozenset({
    ".DS_Store",
    "Thumbs.db",
    ".env",
})

EXCLUDED_SUFFIXES = (
    ".pyc",
    ".pyo",
    ".log",
    ".dump",
    ".sql",
    ".bak",
    ".key",
    ".pem",
    ".p12",
    ".pfx",
    ".sqlite",
    ".sqlite3",
)


def _toolkit_version() -> str:
    try:
        return _pkg_version("odoo-dev-toolkit")
    except PackageNotFoundError:
        return "dev"


def _derive_slug(root: Path, explicit: str = "") -> str:
    raw = (explicit or root.name).strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")[:40]
    if not slug or not SLUG_RE.fullmatch(slug):
        raise ValueError(
            "No se pudo derivar un nombre técnico válido para el paquete. "
            "Indica --name con minúsculas, números y guion bajo (ej. mi_proyecto)."
        )
    return slug


def _detect_series_from_manifests(root: Path) -> set[str]:
    """Inspect addon manifests across known project layouts without following symlinks."""
    hints: set[str] = set()
    candidate_containers: list[Path] = [root]
    for top_name in ("addons", "mnt"):
        top = root / top_name
        if top.is_dir() and not top.is_symlink():
            candidate_containers.append(top)
            for child in sorted(top.iterdir()):
                if child.name.startswith(".") or child.is_symlink() or not child.is_dir():
                    continue
                candidate_containers.append(child)
                # One more level for addons/oca/<repo> or addons/third-party/<repo>
                for grand in sorted(child.iterdir()):
                    if grand.name.startswith(".") or grand.is_symlink() or not grand.is_dir():
                        continue
                    if (grand / "__manifest__.py").is_file():
                        continue
                    candidate_containers.append(grand)

    seen: set[Path] = set()
    for folder in candidate_containers:
        resolved = folder.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        for entry in sorted(folder.iterdir()):
            if entry.name.startswith(".") or entry.is_symlink() or not entry.is_dir():
                continue
            mf = entry / "__manifest__.py"
            if not mf.is_file() or mf.is_symlink():
                continue
            try:
                hint = read_manifest(mf).get("series_hint")
            except (OSError, SyntaxError, ValueError, TypeError):
                continue
            if hint:
                hints.add(hint)
    return hints


def _detect_series_from_docker_files(root: Path) -> set[str]:
    """Inspect existing Dockerfiles or Compose files for `odoo:1X.0` references."""
    hints: set[str] = set()
    candidates = (
        "Dockerfile",
        "docker/prod/Dockerfile",
        "docker/local/Dockerfile",
        "dockerfile_local/local.dockerfile",
        "compose.yaml",
        "compose.prod.yaml",
        "compose.local.yaml",
        "docker-compose.yaml",
        "local-docker-compose.yaml",
    )
    for rel in candidates:
        path = root / rel
        if not path.is_file() or path.is_symlink():
            continue
        try:
            if path.stat().st_size > 65536:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in DOCKER_ODOO_SERIES_RE.finditer(text):
            hints.add(f"{match.group(1)}.0")
    return hints


def detect_series(root: Path) -> str | None:
    """Detect Odoo series from project metadata, addon manifests, or Docker/Compose files."""
    prof = load_profile(root)
    if prof and prof.get("series"):
        return f"{major_version(prof['series'])}.0"

    mf_hints = _detect_series_from_manifests(root)
    if len(mf_hints) == 1:
        return next(iter(mf_hints))
    if len(mf_hints) > 1:
        found = ", ".join(sorted(mf_hints))
        raise ValueError(
            f"Se detectaron múltiples series en los manifiestos ({found}). "
            "Indica la serie destino explícitamente con -v."
        )

    docker_hints = _detect_series_from_docker_files(root)
    if len(docker_hints) == 1:
        return next(iter(docker_hints))
    if len(docker_hints) > 1:
        found = ", ".join(sorted(docker_hints))
        raise ValueError(
            f"Se detectaron múltiples series en Dockerfile/Compose ({found}). "
            "Indica la serie destino explícitamente con -v."
        )
    return None


def _resolve_series(root: Path, version: str) -> str:
    if version:
        return f"{major_version(version)}.0"
    detected = detect_series(root)
    if detected:
        return detected
    raise ValueError(
        "No se detectó la versión de Odoo del proyecto. "
        "Indícala con -v 17, -v 18 o -v 19 (o ejecuta primero odoo-dev init . -v 19)."
    )


def _validate_overrides(
    *,
    db_name: str = "",
    db_host: str = "",
    http_port: int = 0,
    gevent_port: int = 0,
) -> dict:
    overrides: dict = {}
    if db_name:
        clean_db = db_name.strip()
        if not DB_NAME_RE.fullmatch(clean_db):
            raise ValueError("ODOO_DB_NAME inválido (usa minúsculas, números y guion bajo, iniciando en letra).")
        overrides["db_name"] = clean_db
    if db_host:
        clean_host = db_host.strip()
        if not HOST_RE.fullmatch(clean_host):
            raise ValueError("ODOO_DB_HOST inválido (solo letras, números, puntos, guiones o ':').")
        overrides["db_host"] = clean_host
    if http_port:
        if not (1024 <= int(http_port) <= 65535):
            raise ValueError("El puerto HTTP debe estar entre 1024 y 65535.")
        overrides["http_port"] = int(http_port)
    if gevent_port:
        if not (1024 <= int(gevent_port) <= 65535):
            raise ValueError("El puerto gevent debe estar entre 1024 y 65535.")
        overrides["gevent_port"] = int(gevent_port)
    return overrides


def load_deploy_config(root: Path) -> dict:
    """Load saved non-secret deployment preferences from .odoo-dev-deploy.json if present."""
    path = Path(root).expanduser().resolve() / DEPLOY_CONFIG_FILE
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
        raise ValueError(f"Archivo de preferencias de despliegue inválido: {path}.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError(f"Formato inválido en {DEPLOY_CONFIG_FILE}.")
    result: dict = {}
    for key in ALLOWED_DEPLOY_CONFIG_KEYS:
        if key in data and data[key] is not None:
            result[key] = data[key]
    if "profile" in result and result["profile"] not in PROFILES:
        raise ValueError(f"Perfil inválido en {DEPLOY_CONFIG_FILE}: {result['profile']!r}.")
    _validate_overrides(
        db_name=str(result.get("db_name", "") or ""),
        db_host=str(result.get("db_host", "") or ""),
        http_port=int(result.get("http_port", 0) or 0),
        gevent_port=int(result.get("gevent_port", 0) or 0),
    )
    return result


def save_deploy_config(root: Path, config: dict) -> Path:
    """Atomically save non-secret deployment preferences to .odoo-dev-deploy.json."""
    target_root = Path(root).expanduser().resolve()
    if not target_root.is_dir() or target_root.is_symlink():
        raise ValueError("Carpeta de proyecto inválida para guardar preferencias de despliegue.")
    path = target_root / DEPLOY_CONFIG_FILE
    if path.exists() and path.is_symlink():
        raise ValueError(f"No se permite enlace simbólico en {DEPLOY_CONFIG_FILE}.")
    clean: dict = {"schema": 1}
    for key in sorted(ALLOWED_DEPLOY_CONFIG_KEYS):
        if key in config and config[key] not in (None, "", 0):
            clean[key] = config[key]
        elif key in ("local_db", "with_ci", "with_k8s") and key in config:
            clean[key] = bool(config[key])
    if "profile" in clean and clean["profile"] not in PROFILES:
        raise ValueError(f"Perfil inválido: {clean['profile']!r}.")
    _validate_overrides(
        db_name=str(clean.get("db_name", "") or ""),
        db_host=str(clean.get("db_host", "") or ""),
        http_port=int(clean.get("http_port", 0) or 0),
        gevent_port=int(clean.get("gevent_port", 0) or 0),
    )
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=target_root, delete=False) as tmp:
        json.dump(clean, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
        staged = Path(tmp.name)
    staged.replace(path)
    return path


def compute_deployment_sizing(
    profile: str = "docker",
    *,
    cpus: float = 0.0,
    ram_gb: float = 0.0,
    pg_ram_gb: float = 0.0,
    local_db: bool = False,
) -> tuple[dict, list[str]]:
    """Compute conservative Odoo + PostgreSQL budgets backed by `sizing.infrastructure_baseline`."""
    if profile not in PROFILES:
        raise ValueError(f"Perfil de despliegue inválido: {profile!r}. Usa: {', '.join(PROFILES)}.")
    if cpus < 0 or ram_gb < 0 or pg_ram_gb < 0:
        raise ValueError("Los valores de CPU y RAM deben ser positivos (o 0 para usar el perfil base).")

    warnings: list[str] = []
    defaults = {
        "docker": (4.0, 8.0, 0.0, True),
        "cloud": (4.0, 8.0, 8.0, False),
        "bigdata": (8.0, 16.0, 16.0, False),
    }
    def_cpus, def_ram, def_pg_ram, def_include_db = defaults[profile]
    eff_cpus = float(cpus) if cpus > 0 else def_cpus
    eff_ram_gb = float(ram_gb) if ram_gb > 0 else def_ram
    include_db = True if (profile == "docker" or (profile == "bigdata" and local_db)) else def_include_db

    usable_mib = max(1024, int(eff_ram_gb * 1024 * 0.85))
    if include_db:
        if eff_ram_gb < 4.0:
            warnings.append(
                f"{eff_ram_gb:g} GiB RAM es ajustado para Odoo + PostgreSQL juntos en producción; "
                "considera >= 4 GiB o separar PostgreSQL (--profile cloud)."
            )
        odoo_ram_mib = max(1024, int(usable_mib * 0.58))
        pg_ram_mib = int(pg_ram_gb * 1024) if pg_ram_gb > 0 else max(1024, usable_mib - odoo_ram_mib)
        odoo_cpus = max(1.0, round(eff_cpus * 0.60, 2))
        pg_cpus = max(0.5, round(max(0.5, eff_cpus - odoo_cpus), 2))
    else:
        odoo_ram_mib = max(1024, usable_mib)
        pg_ram_mib = int((pg_ram_gb if pg_ram_gb > 0 else def_pg_ram) * 1024)
        odoo_cpus = max(1.0, round(eff_cpus * 0.85, 2))
        pg_cpus = max(2.0, round(eff_cpus, 2))

    if profile == "bigdata":
        worker_peak_mib = 512
        odoo_reserved_mib = min(odoo_ram_mib - 512, max(768, int(odoo_ram_mib * 0.30)))
        work_mem_units = 6
        time_cpu = 300
        time_real = 600
    else:
        worker_peak_mib = 384
        odoo_reserved_mib = min(odoo_ram_mib - 384, max(384, int(odoo_ram_mib * 0.24)))
        work_mem_units = 4
        time_cpu = 60
        time_real = 120

    if odoo_reserved_mib < 256:
        odoo_reserved_mib = max(128, odoo_ram_mib // 4)

    peak_queries = max(8, int(pg_cpus * (6 if profile == "bigdata" else 4)))
    query_budget_mib = max(64, int(pg_ram_mib * 0.15))
    odoo_http_cpus = max(1.0, round(odoo_cpus - (0.5 if odoo_cpus >= 2.0 else 0.0), 2))

    baseline = infrastructure_baseline(
        postgres_ram_mib=pg_ram_mib,
        postgres_cpus=pg_cpus,
        peak_queries=peak_queries,
        query_budget_mib=query_budget_mib,
        work_mem_units_per_query=work_mem_units,
        odoo_ram_mib=odoo_ram_mib,
        odoo_http_cpus=odoo_http_cpus,
        worker_peak_mib=worker_peak_mib,
        odoo_reserved_mib=odoo_reserved_mib,
    )

    workers = max(1, int(baseline["odoo"].get("workers", 1)))
    max_cron = 2 if (profile == "bigdata" and odoo_cpus >= 4.0) else 1
    pg_max_connections = 200 if (profile == "bigdata" or pg_ram_mib >= 8192) else 100
    total_pools = workers + max_cron + 1
    db_maxconn = min(16 if profile != "bigdata" else 24, max(4, (pg_max_connections * 70 // 100) // total_pools))

    soft_mib = min(2560 if profile == "bigdata" else 1536, max(512, int(worker_peak_mib * 2.5)))
    hard_mib = min(3072 if profile == "bigdata" else 2048, int(soft_mib * 1.25))
    shared_buffers = baseline["postgresql"].get("shared_buffers", f"{max(256, pg_ram_mib // 4)}MB")
    work_mem = baseline["postgresql"].get("work_mem", "4096kB")
    effective_cache = f"{max(512, int(pg_ram_mib * 0.65))}MB"
    maint_work_mem = f"{min(1024 if profile == 'bigdata' else 512, max(64, pg_ram_mib // 16))}MB"
    max_wal = "4GB" if profile == "bigdata" else "2GB"
    shm_mib = min(2048, max(256, pg_ram_mib // 4))

    plan = {
        "profile": profile,
        "include_db": include_db,
        "host": {"cpus": eff_cpus, "ram_gb": eff_ram_gb},
        "odoo": {
            "ram_mib": odoo_ram_mib,
            "mem_limit": f"{odoo_ram_mib}m",
            "cpus": odoo_cpus,
            "pids_limit": 512 if profile == "bigdata" else 256,
            "workers": workers,
            "max_cron_threads": max_cron,
            "db_maxconn": db_maxconn,
            "limit_memory_soft": soft_mib * 1024 * 1024,
            "limit_memory_hard": hard_mib * 1024 * 1024,
            "limit_time_cpu": time_cpu,
            "limit_time_real": time_real,
            "db_sslmode": "prefer" if include_db else "require",
        },
        "postgresql": {
            "ram_mib": pg_ram_mib,
            "mem_limit": f"{pg_ram_mib}m",
            "cpus": pg_cpus,
            "pids_limit": 512 if profile == "bigdata" else 256,
            "shm_size": f"{shm_mib}m",
            "shared_buffers": shared_buffers,
            "work_mem": work_mem,
            "effective_cache_size": effective_cache,
            "maintenance_work_mem": maint_work_mem,
            "max_connections": pg_max_connections,
            "max_wal_size": max_wal,
        },
        "baseline": baseline,
    }
    return plan, warnings


def _collect_repos(root: Path, series: str) -> tuple[list[dict], list[str], str]:
    """Load repositories from odoo-stack.json if present, else auto-discover across layouts."""
    stack_path = root / STACK_FILE
    if stack_path.is_file() and not stack_path.is_symlink():
        spec = _load_stack(root)
        if f"{major_version(spec['series'])}.0" != series:
            raise ValueError(
                f"odoo-stack.json declara Odoo {spec['series']}, pero se solicitó {series}."
            )
        repos: list[dict] = []
        warnings: list[str] = []
        for repo in spec["repositories"]:
            folder = _safe_rel(root, repo["path"])
            if not folder.is_dir():
                raise ValueError(f"Falta la carpeta declarada en odoo-stack.json: {repo['path']}.")
            addons, warn = _scan_addons_in_repo(folder, series)
            warnings.extend(warn)
            git_meta = _git_info(folder) or {}
            repos.append({
                "name": repo["name"],
                "kind": repo["kind"],
                "path": repo["path"],
                "branch": git_meta.get("branch") or repo.get("branch"),
                "commit": git_meta.get("commit"),
                "dirty": bool(git_meta.get("dirty", False)),
                "addons": sorted(addons),
            })
        return repos, warnings, spec.get("base_image", "")

    discovered, warnings = _discover_repositories(root, series)
    repos = []
    for repo in discovered:
        folder = _safe_rel(root, repo["path"])
        git_meta = _git_info(folder) or {}
        repos.append({
            "name": repo["name"],
            "kind": repo["kind"],
            "path": repo["path"],
            "branch": git_meta.get("branch") or repo.get("branch"),
            "commit": git_meta.get("commit"),
            "dirty": bool(git_meta.get("dirty", False)),
            "addons": list(repo.get("addons", [])),
        })
    return repos, warnings, ""


def _should_skip_file(name: str) -> bool:
    if name in EXCLUDED_FILES or name.startswith(".env."):
        return True
    lower = name.lower()
    return any(lower.endswith(suffix) for suffix in EXCLUDED_SUFFIXES)


def _iter_addon_files(repo_dir: Path, addon_names: list[str]) -> list[tuple[str, Path]]:
    """Return sorted (relative_posix_path, host_path) pairs for clean addon files."""
    collected: list[tuple[str, Path]] = []
    for addon_name in sorted(addon_names):
        addon_dir = repo_dir / addon_name
        if addon_dir.is_symlink() or not addon_dir.is_dir():
            raise ValueError(f"Carpeta de addon inválida o con enlace simbólico: {addon_dir}.")
        stack = [addon_dir]
        while stack:
            current = stack.pop()
            for entry in sorted(current.iterdir(), key=lambda p: p.name):
                if entry.is_symlink():
                    raise ValueError(f"Enlace simbólico no permitido en el paquete: {entry}.")
                if entry.is_dir():
                    if entry.name in EXCLUDED_DIRS:
                        continue
                    stack.append(entry)
                elif entry.is_file():
                    if _should_skip_file(entry.name):
                        continue
                    rel = entry.relative_to(repo_dir).as_posix()
                    collected.append((rel, entry))
    collected.sort(key=lambda item: item[0])
    return collected


def _read_requirements(root: Path, *, strict: bool = False) -> tuple[bytes | None, list[str]]:
    req = root / "requirements.txt"
    if not req.exists():
        return None, []
    if req.is_symlink() or not req.is_file():
        raise ValueError("requirements.txt inválido o es un enlace simbólico.")
    text = req.read_text(encoding="utf-8")
    if URL_CREDS_RE.search(text):
        raise ValueError(
            "requirements.txt contiene credenciales embebidas en una URL. "
            "Retíralas antes de exportar el paquete de producción."
        )
    unpinned: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        if "==" not in line and not PINNED_SHA_RE.search(line) and "sha256:" not in line:
            unpinned.append(line)
    warnings: list[str] = []
    if unpinned:
        sample = ", ".join(unpinned[:5])
        msg = f"requirements.txt tiene paquetes sin versión fija (==): {sample}."
        if strict:
            raise ValueError(f"Exportación bloqueada (--strict): {msg}")
        warnings.append(msg)
    return text.encode("utf-8"), warnings


def _run_security_gate(
    root: Path,
    series: str,
    repos: list[dict],
    *,
    strict: bool,
    skip_security_check: bool,
) -> tuple[dict, list[str]]:
    """Run static addon validation + security review on all packaged addons before archiving."""
    if skip_security_check:
        if strict:
            raise ValueError("En modo --strict no se puede omitir la puerta de seguridad pre-export.")
        return {
            "ok": True,
            "skipped": True,
            "addons_checked": 0,
            "errors": 0,
            "warnings": 0,
        }, ["Puerta de seguridad pre-export omitida explícitamente (--skip-security-check). No apto para producción."]

    errors: list[dict] = []
    warnings: list[dict] = []
    addons_checked = 0
    for repo in repos:
        repo_dir = _safe_rel(root, repo["path"])
        for addon_name in repo["addons"]:
            addon_dir = repo_dir / addon_name
            addons_checked += 1
            val = validate_addon(addon_dir, series)
            for item in val.get("findings", []):
                entry = {
                    "source": "validate-addon",
                    "addon": addon_name,
                    "rule": item.get("rule", ""),
                    "severity": item.get("severity", "warning"),
                    "file": item.get("path") or item.get("file") or addon_name,
                    "line": item.get("line"),
                    "message": item.get("message", ""),
                }
                (errors if entry["severity"] == "error" else warnings).append(entry)
            sec = security_review(addon_dir, series)
            for item in sec.get("findings", []):
                entry = {
                    "source": "security",
                    "addon": addon_name,
                    "rule": item.get("rule", ""),
                    "severity": item.get("severity", "warning"),
                    "file": item.get("path") or item.get("file") or addon_name,
                    "line": item.get("line"),
                    "message": item.get("message", ""),
                }
                (errors if entry["severity"] == "error" else warnings).append(entry)

    gate_warnings: list[str] = []
    if errors:
        preview = "; ".join(
            f"{e['addon']}:{e['file']}{(':' + str(e['line'])) if e['line'] else ''} [{e['rule']}] {e['message']}"
            for e in errors[:5]
        )
        raise ValueError(
            f"Exportación bloqueada por la puerta de seguridad ({len(errors)} error(es)): {preview}"
        )
    if warnings:
        if strict:
            preview = "; ".join(
                f"{w['addon']}:{w['file']} [{w['rule']}] {w['message']}"
                for w in warnings[:5]
            )
            raise ValueError(
                f"Exportación bloqueada (--strict) por {len(warnings)} aviso(s) de seguridad/validación: {preview}"
            )
        gate_warnings.append(
            f"Revisión pre-export detectó {len(warnings)} aviso(s) en los módulos. "
            "Ejecuta `odoo-workbench security` para revisarlos antes de subir a producción."
        )

    return {
        "ok": True,
        "skipped": False,
        "addons_checked": addons_checked,
        "errors": 0,
        "warnings": len(warnings),
    }, gate_warnings


def _add_bytes_to_tar(
    tar: tarfile.TarFile,
    arcname: str,
    data: bytes,
    *,
    mode: int = 0o644,
    mtime: int = 0,
) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = mode
    info.mtime = mtime
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    tar.addfile(info, io.BytesIO(data))


def export_bundle(
    project: Path,
    version: str = "",
    *,
    output: Path | None = None,
    name: str = "",
    base_image: str = "",
    pg_image: str = "postgres:17-alpine",
    profile: str | None = None,
    cpus: float | None = None,
    ram_gb: float | None = None,
    pg_ram_gb: float | None = None,
    local_db: bool | None = None,
    db_name: str = "",
    db_host: str = "",
    http_port: int = 0,
    gevent_port: int = 0,
    with_ci: bool | None = None,
    with_k8s: bool | None = None,
    save_config: bool = False,
    skip_security_check: bool = False,
    strict: bool = False,
    force: bool = False,
    dry_run: bool = False,
) -> dict:
    """Export a clean production release tarball (.tar.gz) and companion .env.production.example."""
    root = Path(project).expanduser().resolve()
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Indica una carpeta de proyecto existente y sin enlaces simbólicos.")

    saved = load_deploy_config(root)
    eff_profile = profile if profile is not None else str(saved.get("profile", "docker"))
    eff_cpus = float(cpus) if cpus is not None and cpus > 0 else float(saved.get("cpus", 0.0) or 0.0)
    eff_ram_gb = float(ram_gb) if ram_gb is not None and ram_gb > 0 else float(saved.get("ram_gb", 0.0) or 0.0)
    eff_pg_ram_gb = float(pg_ram_gb) if pg_ram_gb is not None and pg_ram_gb > 0 else float(saved.get("pg_ram_gb", 0.0) or 0.0)
    eff_local_db = bool(local_db) if local_db is not None else bool(saved.get("local_db", False))
    eff_with_ci = bool(with_ci) if with_ci is not None else bool(saved.get("with_ci", False))
    eff_with_k8s = bool(with_k8s) if with_k8s is not None else bool(saved.get("with_k8s", False))

    overrides = _validate_overrides(
        db_name=db_name or str(saved.get("db_name", "") or ""),
        db_host=db_host or str(saved.get("db_host", "") or ""),
        http_port=http_port or int(saved.get("http_port", 0) or 0),
        gevent_port=gevent_port or int(saved.get("gevent_port", 0) or 0),
    )

    series = _resolve_series(root, version)
    slug = _derive_slug(root, name)
    sizing_plan, sizing_warnings = compute_deployment_sizing(
        eff_profile,
        cpus=eff_cpus,
        ram_gb=eff_ram_gb,
        pg_ram_gb=eff_pg_ram_gb,
        local_db=eff_local_db,
    )
    repos, warnings, stack_image = _collect_repos(root, series)
    warnings.extend(sizing_warnings)
    if not repos or not any(r["addons"] for r in repos):
        raise ValueError(
            f"No se encontraron módulos Odoo en {root}. "
            "Verifica que haya carpetas con __manifest__.py (en addons/, mnt/ o en la raíz)."
        )

    security_gate, gate_warnings = _run_security_gate(
        root,
        series,
        repos,
        strict=strict,
        skip_security_check=skip_security_check,
    )
    warnings.extend(gate_warnings)

    image = _validate_image(base_image or stack_image, series)
    pg_img = _validate_image(pg_image, series)
    if strict:
        if not DIGEST_RE.search(image):
            raise ValueError("En modo --strict la imagen base de Odoo debe incluir digest @sha256:... inmutable.")
        if sizing_plan["include_db"] and not DIGEST_RE.search(pg_img):
            raise ValueError("En modo --strict la imagen de PostgreSQL debe incluir digest @sha256:... inmutable.")

    if not DIGEST_RE.search(image):
        warnings.append(
            f"La imagen base '{image}' usa etiqueta mutable; fija un @sha256:... con --base-image antes de producción estricta."
        )

    req_bytes, req_warnings = _read_requirements(root, strict=strict)
    warnings.extend(req_warnings)

    if save_config:
        save_deploy_config(
            root,
            {
                "profile": eff_profile,
                "cpus": eff_cpus,
                "ram_gb": eff_ram_gb,
                "pg_ram_gb": eff_pg_ram_gb,
                "local_db": eff_local_db,
                "with_ci": eff_with_ci,
                "with_k8s": eff_with_k8s,
                **overrides,
            },
        )

    bundle_stem = f"{slug}-{series}-{eff_profile}-release" if eff_profile != "docker" else f"{slug}-{series}-release"
    if output is not None:
        out_path = Path(output).expanduser().resolve()
        if out_path.is_dir() or not out_path.name.endswith((".tar.gz", ".tgz")):
            archive_path = out_path / f"{bundle_stem}.tar.gz"
        else:
            archive_path = out_path
    else:
        archive_path = root / "dist" / "releases" / f"{bundle_stem}.tar.gz"

    if archive_path.is_symlink() or archive_path.parent.is_symlink():
        raise ValueError("No se permiten enlaces simbólicos en la ruta de destino.")

    env_companion = archive_path.parent / f"{bundle_stem}.env.production.example"
    if env_companion.is_symlink():
        raise ValueError("No se permiten enlaces simbólicos en el archivo .env destino.")

    if not dry_run and not force:
        for existing_target in (archive_path, env_companion):
            if existing_target.exists():
                raise ValueError(
                    f"Ya existe {existing_target.name}. Usa --force para sobrescribirlo o elige otra ruta con --output."
                )

    addon_entries: list[tuple[str, bytes, int]] = []
    per_addon_hasher: dict[str, hashlib._Hash] = {}
    for repo in repos:
        repo_dir = _safe_rel(root, repo["path"])
        subpath = repo_archive_subpath(repo)
        for rel_posix, host_file in _iter_addon_files(repo_dir, repo["addons"]):
            data = host_file.read_bytes()
            arc = f"addons/{subpath}/{rel_posix}"
            addon_entries.append((arc, data, 0o644))
            addon_name = rel_posix.split("/", 1)[0]
            hasher = per_addon_hasher.setdefault(addon_name, hashlib.sha256())
            hasher.update(rel_posix.encode("utf-8") + b"\x00" + data + b"\x00")

    addon_hashes = {name: hasher.hexdigest() for name, hasher in sorted(per_addon_hasher.items())}
    addon_hashes_bytes = (json.dumps(addon_hashes, indent=2, sort_keys=True) + "\n").encode("utf-8")
    addon_entries.append(("addons/.addon-hashes.json", addon_hashes_bytes, 0o644))

    env_text = render_env_template(slug, series, pg_img, sizing_plan, overrides=overrides)
    generated_files: list[tuple[str, bytes, int]] = [
        (".dockerignore", render_dockerignore().encode("utf-8"), 0o644),
        (".env.production.example", env_text.encode("utf-8"), 0o644),
        ("Dockerfile", render_dockerfile(slug, series, image, repos, has_requirements=req_bytes is not None, profile=eff_profile).encode("utf-8"), 0o644),
        ("README-DEPLOY.md", render_readme_deploy(slug, series, repos, sizing_plan, with_ci=eff_with_ci, with_k8s=eff_with_k8s).encode("utf-8"), 0o644),
        ("compose.prod.yaml", render_compose_prod(slug, series, pg_img, sizing_plan, overrides=overrides).encode("utf-8"), 0o644),
        ("deploy.sh", render_deploy_sh(series, sizing_plan).encode("utf-8"), 0o755),
        ("docker/entrypoint.py", render_entrypoint_py().encode("utf-8"), 0o755),
        (f"etc/postgresql-{eff_profile}.conf.example", render_pg_tuning_conf(slug, sizing_plan).encode("utf-8"), 0o644),
    ]
    if req_bytes is not None:
        generated_files.append(("requirements.txt", req_bytes, 0o644))
    if eff_with_ci:
        generated_files.extend([
            ("ci/audit-release.sh", render_audit_release_sh().encode("utf-8"), 0o755),
            ("ci/github-actions-release.yml", render_ci_github_workflow(slug, series).encode("utf-8"), 0o644),
            ("ci/gitlab-ci.example.yml", render_ci_gitlab(slug, series).encode("utf-8"), 0o644),
        ])
    if eff_with_k8s:
        for rel_k8s, content_k8s in render_k8s_manifests(slug, series, sizing_plan, overrides=overrides).items():
            generated_files.append((rel_k8s, content_k8s.encode("utf-8"), 0o644))

    now_utc = datetime.now(timezone.utc)
    release_mtime = int(now_utc.timestamp())
    digest_ok = bool(DIGEST_RE.search(image)) and (not sizing_plan["include_db"] or bool(DIGEST_RE.search(pg_img)))
    manifest_payload = {
        "schema": 2,
        "generator": f"odoo-workbench {_toolkit_version()}",
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": slug,
        "series": series,
        "profile": eff_profile,
        "include_db": sizing_plan["include_db"],
        "base_image": image,
        "postgres_image": pg_img if sizing_plan["include_db"] else None,
        "digest_pinned": digest_ok,
        "dockerfile_mode": "multi-stage",
        "config_renderer": "python-runtime-tmpfs (zero-sed)",
        "secrets_mode": "runtime-mounted-files (/run/secrets/*)",
        "has_requirements": req_bytes is not None,
        "with_ci": eff_with_ci,
        "with_k8s": eff_with_k8s,
        "deploy_overrides": overrides,
        "security_gate": security_gate,
        "sizing": sizing_plan,
        "repositories": repos,
        "addon_hashes": addon_hashes,
        "addon_count": sum(len(r["addons"]) for r in repos),
    }
    manifest_bytes = (json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    generated_files.append(("RELEASE-MANIFEST.json", manifest_bytes, 0o644))

    all_entries = sorted([*generated_files, *addon_entries], key=lambda item: item[0])
    checksum_lines = [
        f"{hashlib.sha256(data).hexdigest()}  {rel}"
        for rel, data, _ in all_entries
    ]
    checksum_bytes = ("\n".join(checksum_lines) + "\n").encode("utf-8")
    all_entries.append(("SHA256SUMS", checksum_bytes, 0o644))

    result = {
        "ok": True,
        "status": "would_export" if dry_run else "exported",
        "dry_run": dry_run,
        "project": slug,
        "series": series,
        "profile": eff_profile,
        "include_db": sizing_plan["include_db"],
        "base_image": image,
        "postgres_image": pg_img if sizing_plan["include_db"] else None,
        "digest_pinned": digest_ok,
        "dockerfile_mode": "multi-stage",
        "archive": str(archive_path),
        "env_file": str(env_companion),
        "repositories": repos,
        "addon_hashes": addon_hashes,
        "addon_count": sum(len(r["addons"]) for r in repos),
        "files_packaged": len(all_entries),
        "has_requirements": req_bytes is not None,
        "with_ci": eff_with_ci,
        "with_k8s": eff_with_k8s,
        "deploy_overrides": overrides,
        "config_saved": bool(save_config),
        "security_gate": security_gate,
        "sizing": {
            "host": sizing_plan["host"],
            "odoo": sizing_plan["odoo"],
            "postgresql": sizing_plan["postgresql"],
        },
        "config_renderer": "python-runtime-tmpfs",
        "warnings": warnings,
        "runtime_validation": "not-run",
    }
    if dry_run:
        return result

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("wb", dir=archive_path.parent, delete=False) as tmp_tar:
        staged_tar = Path(tmp_tar.name)
    try:
        with tarfile.open(staged_tar, "w:gz", compresslevel=6) as tar:
            for rel, data, mode in all_entries:
                _add_bytes_to_tar(tar, f"{PurePosixPath(bundle_stem) / rel}", data, mode=mode, mtime=release_mtime)
        staged_tar.replace(archive_path)
    except Exception:
        staged_tar.unlink(missing_ok=True)
        raise

    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=env_companion.parent, delete=False) as tmp_env:
        tmp_env.write(env_text)
        staged_env = Path(tmp_env.name)
    staged_env.replace(env_companion)

    result["archive_sha256"] = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    result["archive_size_bytes"] = archive_path.stat().st_size
    return result


def execute(args) -> dict:
    return export_bundle(
        getattr(args, "path", Path.cwd()),
        getattr(args, "odoo_version", "") or "",
        output=getattr(args, "output", None),
        name=getattr(args, "name", "") or "",
        base_image=getattr(args, "base_image", "") or "",
        pg_image=getattr(args, "pg_image", "") or "postgres:17-alpine",
        profile=getattr(args, "profile", None),
        cpus=getattr(args, "cpus", None),
        ram_gb=getattr(args, "ram_gb", None),
        pg_ram_gb=getattr(args, "pg_ram_gb", None),
        local_db=getattr(args, "local_db", None),
        db_name=getattr(args, "db_name", "") or "",
        db_host=getattr(args, "db_host", "") or "",
        http_port=int(getattr(args, "http_port", 0) or 0),
        gevent_port=int(getattr(args, "gevent_port", 0) or 0),
        with_ci=getattr(args, "with_ci", None),
        with_k8s=getattr(args, "with_k8s", None),
        save_config=bool(getattr(args, "save_config", False)),
        skip_security_check=bool(getattr(args, "skip_security_check", False)),
        strict=bool(getattr(args, "strict", False)),
        force=bool(getattr(args, "force", False)),
        dry_run=bool(getattr(args, "dry_run", False)),
    )
