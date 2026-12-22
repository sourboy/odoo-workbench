"""Reproducible Odoo repository stack manifest, commit lockfile, and hardened Dockerfile generator.

Pure Python standard library (plus read-only local git commands). Never follows
symlinks, never embeds secrets in Dockerfiles, and never approves production releases.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from tempfile import NamedTemporaryFile

from .guidance import major_version
from .inventory import manifest as read_manifest

STACK_FILE = "odoo-stack.json"
LOCK_FILE = "odoo-stack.lock.json"
IMAGE_RE = re.compile(r"^[a-z0-9][a-z0-9._/@:-]{2,200}$")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
REPO_KINDS = ("enterprise", "custom", "oca", "third-party")
DIGEST_RE = re.compile(r"@sha256:[0-9a-f]{64}$")


def _safe_rel(root: Path, rel: str) -> Path:
    if not isinstance(rel, str) or not rel.strip():
        raise ValueError("Ruta de repositorio vacía en odoo-stack.json.")
    pure = PurePosixPath(rel)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"Ruta fuera del proyecto no permitida: {rel!r}.")
    target = root.joinpath(*pure.parts)
    if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Ruta de repositorio inválida o con enlace simbólico: {rel!r}.")
    return target


def _safe_file(path: Path, root: Path) -> Path:
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError(f"No se permiten enlaces simbólicos en {path.name}.")
    if not path.parent.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Destino fuera del proyecto: {path}.")
    return path


def _validate_image(image: str, series: str) -> str:
    value = (image or f"odoo:{series}").strip()
    if not IMAGE_RE.fullmatch(value) or "\n" in value or "\r" in value:
        raise ValueError("Referencia de imagen Docker inválida (sin espacios ni caracteres de control).")
    return value


def _scan_addons_in_repo(repo_dir: Path, expected_series: str) -> tuple[dict[str, str], list[str]]:
    addons: dict[str, str] = {}
    warnings: list[str] = []
    if not repo_dir.is_dir():
        return addons, warnings
    for entry in sorted(repo_dir.iterdir()):
        if entry.name.startswith(".") or not entry.is_dir():
            continue
        if entry.is_symlink():
            raise ValueError(f"Enlace simbólico no permitido en addon: {entry}.")
        mf = entry / "__manifest__.py"
        if not mf.is_file():
            continue
        if mf.is_symlink():
            raise ValueError(f"Enlace simbólico no permitido en manifiesto: {mf}.")
        meta = read_manifest(mf)
        hint = meta.get("series_hint")
        if hint and hint != expected_series:
            warnings.append(f"{entry.name}: manifiesto declara {hint}, esperado {expected_series}.")
        digest = hashlib.sha256(mf.read_bytes()).hexdigest()
        addons[entry.name] = digest
    return addons, warnings


def _run_git_local(repo_dir: Path, *args: str) -> tuple[int, str]:
    git = shutil.which("git")
    if not git:
        return 127, ""

    async def _exec() -> tuple[int, str]:
        proc = await asyncio.create_subprocess_exec(
            git, "-C", str(repo_dir), *args,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), 10)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return 124, ""
        return proc.returncode or 0, out.decode("utf-8", errors="replace").strip()

    return asyncio.run(_exec())


def _git_info(repo_dir: Path) -> dict | None:
    git_entry = repo_dir / ".git"
    if not git_entry.exists():
        return None
    if git_entry.is_symlink():
        raise ValueError(f"Enlace simbólico no permitido en .git de {repo_dir}.")

    code, commit = _run_git_local(repo_dir, "rev-parse", "HEAD")
    if code != 0 or not SHA40_RE.fullmatch(commit):
        return {"commit": None, "branch": None, "dirty": True}
    _, branch = _run_git_local(repo_dir, "symbolic-ref", "--short", "-q", "HEAD")
    _, porcelain = _run_git_local(repo_dir, "status", "--porcelain")
    return {"commit": commit, "branch": branch or None, "dirty": bool(porcelain)}


def _discover_repositories(root: Path, series: str) -> tuple[list[dict], list[str]]:
    repos: list[dict] = []
    warnings: list[str] = []
    seen_addons: dict[str, str] = {}
    seen_dirs: set[Path] = set()

    def register(name: str, kind: str, folder: Path) -> None:
        if folder.is_symlink():
            raise ValueError(f"Enlace simbólico no permitido en {folder}.")
        if not folder.is_dir():
            return
        resolved = folder.resolve()
        if resolved in seen_dirs:
            return
        seen_dirs.add(resolved)
        addons, warn = _scan_addons_in_repo(folder, series)
        warnings.extend(warn)
        if not addons and kind != "custom":
            return
        for addon_name in addons:
            if addon_name in seen_addons:
                raise ValueError(f"Addon duplicado '{addon_name}' en {seen_addons[addon_name]} y {folder.relative_to(root).as_posix()}.")
            seen_addons[addon_name] = folder.relative_to(root).as_posix()
        rel = folder.relative_to(root).as_posix()
        git_meta = _git_info(folder)
        entry = {
            "name": name,
            "kind": kind,
            "path": rel,
            "addons": sorted(addons),
        }
        if git_meta and git_meta.get("branch"):
            entry["branch"] = git_meta["branch"]
        repos.append(entry)

    def child_map(parent: Path) -> dict[str, Path]:
        if not parent.is_dir() or parent.is_symlink():
            return {}
        return {entry.name.lower(): entry for entry in sorted(parent.iterdir()) if not entry.name.startswith(".")}

    def register_tree(container: Path | None, kind: str, fallback_name: str = "") -> None:
        """Register either direct addons in container or nested addon repositories inside it."""
        if container is None or not container.is_dir() or container.is_symlink():
            return
        if container.resolve() in seen_dirs:
            return
        direct_addons, _ = _scan_addons_in_repo(container, series)
        if direct_addons:
            name = fallback_name or container.name.lower()
            if not REPO_NAME_RE.fullmatch(name):
                name = kind
            register(name, kind, container)
            return
        for child in sorted(container.iterdir()):
            if child.name.startswith(".") or not child.is_dir():
                continue
            if child.is_symlink():
                raise ValueError(f"Enlace simbólico no permitido en {child}.")
            if not REPO_NAME_RE.fullmatch(child.name):
                raise ValueError(f"Nombre de repositorio inválido: {child.name!r}.")
            register(child.name, kind, child)

    addons_root = root / "addons"
    if addons_root.is_dir() and not addons_root.is_symlink():
        kids = child_map(addons_root)
        if "enterprise" in kids:
            register("enterprise", "enterprise", kids["enterprise"])
        if "custom" in kids:
            register("custom", "custom", kids["custom"])
        if "shared" in kids:
            shared_dir = kids["shared"]
            if shared_dir.is_dir() and not shared_dir.is_symlink():
                shared_addons, _ = _scan_addons_in_repo(shared_dir, series)
                if shared_addons:
                    register("shared", "custom", shared_dir)
        register_tree(kids.get("oca"), "oca", "oca")
        register_tree(kids.get("third-party"), "third-party")
        register_tree(kids.get("odoo-apps"), "third-party", "odoo-apps")
        # Direct addons directly inside addons/ (e.g., addons/my_module/__manifest__.py)
        direct_in_addons, _ = _scan_addons_in_repo(addons_root, series)
        if direct_in_addons:
            register("addons", "custom", addons_root)

    mnt_root = root / "mnt"
    if not repos and mnt_root.is_dir() and not mnt_root.is_symlink():
        mnt_kids = child_map(mnt_root)
        for folder_key, kind, repo_label in (
            ("enterprise", "enterprise", "enterprise"),
            ("addons", "custom", "addons"),
            ("addons-customize", "custom", "addons-customize"),
            ("custom", "custom", "custom"),
            ("oca", "oca", "oca"),
            ("third-party", "third-party", "third-party"),
        ):
            register_tree(mnt_kids.get(folder_key), kind, repo_label)

    if not repos:
        # Plain addon repository or folder containing addon directories directly.
        addons, warn = _scan_addons_in_repo(root, series)
        warnings.extend(warn)
        if addons:
            git_meta = _git_info(root)
            entry = {"name": root.name if REPO_NAME_RE.fullmatch(root.name) else "custom",
                     "kind": "custom", "path": ".", "addons": sorted(addons)}
            if git_meta and git_meta.get("branch"):
                entry["branch"] = git_meta["branch"]
            repos.append(entry)

    return repos, warnings


def _atomic_json(path: Path, payload: dict) -> None:
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as tmp:
        json.dump(payload, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
        staged = Path(tmp.name)
    staged.replace(path)


def stack_init(project: Path, version: str, *, base_image: str = "", force: bool = False, dry_run: bool = False) -> dict:
    root = Path(project).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Indica una carpeta de proyecto existente.")
    series = f"{major_version(version)}.0"
    image = _validate_image(base_image, series)
    repos, warnings = _discover_repositories(root, series)
    manifest_data = {
        "schema": 1,
        "series": series,
        "base_image": image,
        "repositories": repos,
    }
    dest = _safe_file(root / STACK_FILE, root)
    if dest.exists() and not force:
        raise ValueError(f"Ya existe {STACK_FILE}. Usa --force para regenerarlo o stack lock para fijar commits.")
    if dry_run:
        return {"ok": True, "status": "would_create", "dry_run": True, "path": str(dest),
                "series": series, "base_image": image, "repositories": repos,
                "warnings": warnings, "runtime_validation": "not-run"}
    _atomic_json(dest, manifest_data)
    return {"ok": True, "status": "created", "path": str(dest), "series": series,
            "base_image": image, "repositories": repos, "warnings": warnings,
            "runtime_validation": "not-run"}


def _load_stack(root: Path) -> dict:
    path = _safe_file(root / STACK_FILE, root)
    if not path.is_file():
        raise ValueError(f"Falta {STACK_FILE} en {root}. Ejecuta odoo-dev stack init . -v SERIE primero.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != 1
            or not isinstance(data.get("repositories"), list) or not isinstance(data.get("series"), str)):
        raise ValueError(f"Formato inválido en {STACK_FILE}.")
    _validate_image(data.get("base_image", ""), data["series"])
    for repo in data["repositories"]:
        if (not isinstance(repo, dict) or repo.get("kind") not in REPO_KINDS
                or not REPO_NAME_RE.fullmatch(str(repo.get("name", "")))):
            raise ValueError(f"Entrada de repositorio inválida en {STACK_FILE}.")
        _safe_rel(root, repo.get("path", ""))
    return data


def stack_lock(project: Path, *, allow_dirty: bool = False, dry_run: bool = False) -> dict:
    root = Path(project).expanduser().resolve()
    spec = _load_stack(root)
    series = f"{major_version(spec['series'])}.0"
    locked_repos = []
    warnings: list[str] = []
    seen_addons: dict[str, str] = {}

    for repo in spec["repositories"]:
        folder = _safe_rel(root, repo["path"])
        if not folder.is_dir():
            raise ValueError(f"Falta la carpeta del repositorio declarada: {repo['path']}.")
        addons, warn = _scan_addons_in_repo(folder, series)
        warnings.extend(warn)
        for addon_name in addons:
            if addon_name in seen_addons:
                raise ValueError(f"Addon duplicado '{addon_name}' entre {seen_addons[addon_name]} y {repo['path']}.")
            seen_addons[addon_name] = repo["path"]
        git_meta = _git_info(folder)
        if git_meta:
            branch = git_meta.get("branch")
            if branch and re.fullmatch(r"\d+\.\d+", branch) and branch != series:
                raise ValueError(f"Rama Git '{branch}' en {repo['path']} incompatible con Odoo {series}.")
            if git_meta.get("dirty") and not allow_dirty:
                raise ValueError(f"El repositorio {repo['path']} tiene cambios sin confirmar. Haz commit o usa --allow-dirty.")
        locked_repos.append({
            "name": repo["name"],
            "kind": repo["kind"],
            "path": repo["path"],
            "branch": (git_meta or {}).get("branch") or repo.get("branch"),
            "commit": (git_meta or {}).get("commit"),
            "dirty": bool((git_meta or {}).get("dirty", False)),
            "addons": addons,
        })

    lock_data = {
        "schema": 1,
        "series": series,
        "base_image": spec["base_image"],
        "repositories": locked_repos,
    }
    dest = _safe_file(root / LOCK_FILE, root)
    if dry_run:
        return {"ok": True, "status": "would_lock", "dry_run": True, "path": str(dest),
                "series": series, "repositories": locked_repos, "warnings": warnings,
                "runtime_validation": "not-run"}
    _atomic_json(dest, lock_data)
    return {"ok": True, "status": "locked", "path": str(dest), "series": series,
            "repositories": locked_repos, "warnings": warnings, "runtime_validation": "not-run"}


def stack_check(project: Path) -> dict:
    root = Path(project).expanduser().resolve()
    spec = _load_stack(root)
    series = f"{major_version(spec['series'])}.0"
    lock_path = _safe_file(root / LOCK_FILE, root)
    findings: list[dict] = []

    def add(rule: str, severity: str, file: str, message: str) -> None:
        findings.append(dict(rule=rule, severity=severity, file=file, line=None, message=message))

    if not DIGEST_RE.search(spec["base_image"]):
        add("stack.image_digest", "warning", STACK_FILE,
            f"La imagen base '{spec['base_image']}' usa etiqueta mutable; fija un @sha256:... antes de producción.")

    if not lock_path.is_file():
        add("stack.lock_missing", "error", LOCK_FILE,
            f"Falta {LOCK_FILE}. Ejecuta odoo-dev stack lock . para fijar los commits y manifiestos.")
        return {"ok": False, "series": series, "findings": findings, "errors": 1,
                "warnings": len(findings) - 1, "release_status": "blocked",
                "runtime_validation": "not-run"}

    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if not isinstance(lock, dict) or lock.get("schema") != 1 or not isinstance(lock.get("repositories"), list):
        raise ValueError(f"Formato inválido en {LOCK_FILE}.")
    if lock.get("series") != series:
        add("stack.series_mismatch", "error", LOCK_FILE,
            f"Serie bloqueada ({lock.get('series')}) difiere de {STACK_FILE} ({series}).")

    locked_map = {r["path"]: r for r in lock["repositories"] if isinstance(r, dict) and "path" in r}
    seen_addons: dict[str, str] = {}

    for repo in spec["repositories"]:
        rel = repo["path"]
        try:
            folder = _safe_rel(root, rel)
        except ValueError as exc:
            add("stack.symlink", "error", rel, str(exc))
            continue
        if not folder.is_dir():
            add("stack.missing_repo", "error", rel, f"Falta la carpeta del repositorio {rel}.")
            continue
        try:
            addons, warn = _scan_addons_in_repo(folder, series)
        except ValueError as exc:
            add("stack.symlink", "error", rel, str(exc))
            continue
        for w in warn:
            add("stack.manifest_series", "warning", rel, w)
        for addon_name in addons:
            if addon_name in seen_addons:
                add("stack.duplicate_addon", "error", rel,
                    f"Addon duplicado '{addon_name}' (también en {seen_addons[addon_name]}).")
            seen_addons[addon_name] = rel

        expected = locked_map.get(rel)
        if not expected:
            add("stack.unlocked_repo", "error", rel, f"Repositorio '{rel}' no figura en {LOCK_FILE}.")
            continue
        git_meta = _git_info(folder)
        if git_meta:
            branch = git_meta.get("branch")
            if branch and re.fullmatch(r"\d+\.\d+", branch) and branch != series:
                add("stack.branch_mismatch", "error", rel, f"Rama Git '{branch}' incompatible con {series}.")
            if git_meta.get("dirty"):
                add("stack.dirty_repo", "error", rel, f"El repositorio {rel} tiene cambios sin confirmar.")
            if expected.get("commit") and git_meta.get("commit") != expected.get("commit"):
                add("stack.commit_drift", "error", rel,
                    f"Commit actual ({git_meta.get('commit')}) difiere del fijado ({expected.get('commit')}).")
        if addons != expected.get("addons", {}):
            add("stack.manifest_changed", "error", rel,
                f"Los manifiestos de {rel} cambiaron respecto a {LOCK_FILE}. Revisa y vuelve a ejecutar stack lock.")

    errors = sum(f["severity"] == "error" for f in findings)
    return {
        "ok": not errors,
        "series": series,
        "repositories_checked": len(spec["repositories"]),
        "addons_checked": len(seen_addons),
        "findings": findings,
        "errors": errors,
        "warnings": len(findings) - errors,
        "release_status": "blocked" if errors else "requires_project_validation",
        "runtime_validation": "not-run",
    }


def render_dockerfile(spec: dict, *, base_image: str = "") -> str:
    series = spec["series"]
    image = _validate_image(base_image or spec["base_image"], series)
    copy_lines = []
    addons_paths = ["/usr/lib/python3/dist-packages/odoo/addons"]
    for repo in spec["repositories"]:
        rel = repo["path"]
        kind = repo["kind"]
        name = repo["name"]
        dest = f"/mnt/extra-addons/{kind}/{name}"
        src = "./" if rel == "." else f"./{rel}/"
        copy_lines.append(f"COPY --chown=odoo:odoo {src} {dest}/")
        addons_paths.append(dest)
    copies = "\n".join(copy_lines) if copy_lines else "# Sin repositorios adicionales declarados todavía."
    addons_csv = ",".join(addons_paths)
    digest_note = (
        "# Imagen fijada por digest." if DIGEST_RE.search(image)
        else "# ADVERTENCIA: fija esta imagen base por @sha256:... antes de staging o producción."
    )
    return f"""# Dockerfile reproducible y endurecido generado por odoo-dev stack (Odoo {series}).
# Nunca inyectes contraseñas ni API keys con ARG/ENV; usa secretos del runtime.
{digest_note}
FROM {image}

USER root
{copies}
RUN chmod -R a-w /mnt/extra-addons

USER odoo
ENV ODOO_ADDONS_PATH="{addons_csv}"
CMD ["odoo", "--addons-path={addons_csv}", "--no-database-list"]
"""


def stack_dockerfile(project: Path, *, base_image: str = "", output: Path | None = None,
                     force: bool = False, strict: bool = False, dry_run: bool = False) -> dict:
    root = Path(project).expanduser().resolve()
    spec = _load_stack(root)
    image = _validate_image(base_image or spec["base_image"], spec["series"])
    if strict and not DIGEST_RE.search(image):
        raise ValueError("En modo --strict la imagen base debe incluir digest @sha256:... inmutable.")
    content = render_dockerfile(spec, base_image=image)
    dest = _safe_file((output.expanduser().resolve() if output else root / "Dockerfile"), root)
    if dest.exists() and not force:
        raise ValueError(f"Ya existe {dest.name}. Usa --force para sobrescribirlo o --dry-run para previsualizar.")
    if dry_run:
        return {"ok": True, "status": "would_create", "dry_run": True, "path": str(dest),
                "series": spec["series"], "base_image": image,
                "digest_pinned": bool(DIGEST_RE.search(image)),
                "dockerfile": content, "runtime_validation": "not-run"}
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=dest.parent, delete=False) as tmp:
        tmp.write(content)
        staged = Path(tmp.name)
    staged.replace(dest)
    return {"ok": True, "status": "created", "path": str(dest), "series": spec["series"],
            "base_image": image, "digest_pinned": bool(DIGEST_RE.search(image)),
            "runtime_validation": "not-run"}


def execute(args) -> dict:
    op = getattr(args, "stack_action", None)
    if not op or op == "check":
        result = stack_check(getattr(args, "path", Path.cwd()))
        if getattr(args, "strict", False) and result["warnings"]:
            result["ok"] = False
            result["release_status"] = "blocked"
        return result
    if op == "init":
        return stack_init(args.path, args.odoo_version, base_image=args.base_image,
                          force=args.force, dry_run=args.dry_run)
    if op == "lock":
        return stack_lock(args.path, allow_dirty=args.allow_dirty, dry_run=args.dry_run)
    if op == "dockerfile":
        return stack_dockerfile(args.path, base_image=args.base_image, output=args.output,
                                force=args.force, strict=args.strict, dry_run=args.dry_run)
    raise ValueError("Subcomando de stack desconocido.")
