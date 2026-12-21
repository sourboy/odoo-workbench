"""Safe local maintenance workflows: selective upgrade, i18n audit/export, and coordinated snapshots.

Preview-first by default: never modifies databases, filestores, or files unless
--run is passed explicitly (and never when --dry-run is active). Pure stdlib.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from tempfile import NamedTemporaryFile

from .inventory import inspect_project, read_source
from .workspace import MARKER, PYTHON, WINDOWS

MODULE_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
LANG_RE = re.compile(r"^[a-z]{2}(?:_[A-Z]{2})?$")
REF_RE = re.compile(r"^[A-Za-z0-9._/~^][A-Za-z0-9._/~^-]{0,79}$")
SNAPSHOT_MANIFEST = "snapshot-manifest.json"
MAX_PO_BYTES = 2_097_152


def _workspace_spec(project: Path) -> tuple[Path, dict]:
    root = Path(project).expanduser().resolve()
    marker = root / MARKER
    if marker.is_symlink() or not marker.is_file():
        raise ValueError(f"Se requiere un workspace de odoo-dev con {MARKER} en {root}.")
    spec = json.loads(read_source(marker))
    if not isinstance(spec, dict) or not isinstance(spec.get("database"), str) or not isinstance(spec.get("series"), str):
        raise ValueError(f"Registro inválido en {marker}.")
    mode = spec.get("mode", "local")
    if mode not in ("local", "docker"):
        raise ValueError("Modo de workspace desconocido.")
    if mode == "local":
        pg_host = spec.get("pg_host", "127.0.0.1")
        if pg_host != "127.0.0.1" and not (not WINDOWS and isinstance(pg_host, str) and pg_host.startswith("/")):
            raise ValueError("Por seguridad, maintain solo opera contra PostgreSQL local (127.0.0.1 o socket local).")
    return root, spec


def _exec_cmd(cmd: list[str], *, cwd: Path | None = None, timeout: int = 10) -> tuple[int, str, str]:
    prog = cmd[0]
    binary = prog if Path(prog).is_absolute() else (shutil.which(prog) or "")
    if not binary:
        return 127, "", f"Ejecutable no encontrado: {prog}"

    async def _run() -> tuple[int, str, str]:
        proc = await asyncio.create_subprocess_exec(
            binary, *cmd[1:],
            cwd=str(cwd) if cwd else None,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return 124, "", "Tiempo de espera agotado"
        return (
            proc.returncode or 0,
            out.decode("utf-8", errors="replace"),
            err.decode("utf-8", errors="replace"),
        )

    return asyncio.run(_run())


def _changed_addons(root: Path, base: str) -> list[str]:
    if not REF_RE.fullmatch(base or "") or base.startswith("-"):
        raise ValueError("Referencia Git --base inválida.")
    custom = root / "addons/custom"
    scan_root = custom if custom.is_dir() else root
    git_root = root if (root / ".git").exists() else scan_root if (scan_root / ".git").exists() else None
    if git_root is None:
        return []
    changed_paths: set[str] = set()
    for args in (["diff", "--name-only", base], ["ls-files", "--others", "--exclude-standard"]):
        rc, stdout, _ = _exec_cmd(["git", "-C", str(git_root), *args], timeout=10)
        if rc == 0:
            changed_paths.update(line.strip() for line in stdout.splitlines() if line.strip())
    found: set[str] = set()
    for rel in changed_paths:
        full = (git_root / rel).resolve()
        if not full.is_relative_to(scan_root.resolve()):
            continue
        rel_parts = full.relative_to(scan_root.resolve()).parts
        if rel_parts:
            candidate = rel_parts[0]
            if MODULE_RE.fullmatch(candidate) and (scan_root / candidate / "__manifest__.py").is_file():
                found.add(candidate)
    return sorted(found)


def _upgrade_command(root: Path, spec: dict, addons: list[str]) -> list[str]:
    db = spec["database"]
    csv_addons = ",".join(addons)
    if spec.get("mode") == "docker":
        return [
            "docker", "compose", "-p", spec["project"], "-f", str(root / "compose.yaml"),
            "run", "--rm", "odoo", "odoo",
            "-d", db, "-u", csv_addons, "--stop-after-init", "--no-http",
        ]
    return [
        str(root / PYTHON), "-B", "-s", "-m", "odoo",
        "-c", str(root / "config/local.conf"),
        "-d", db, "-u", csv_addons, "--stop-after-init", "--no-http",
    ]


def maintain_upgrade(project: Path, *, base: str = "HEAD", addons_csv: str = "",
                     run: bool = False, dry_run: bool = False) -> dict:
    root, spec = _workspace_spec(project)
    if addons_csv.strip():
        addons = [item.strip() for item in addons_csv.split(",") if item.strip()]
        if not addons or any(not MODULE_RE.fullmatch(name) for name in addons):
            raise ValueError("Lista --addons inválida (usa nombres técnicos separados por coma).")
        source = "explicit"
    else:
        addons = _changed_addons(root, base)
        source = f"git:{base}"

    if not addons:
        return {
            "ok": True, "action": "upgrade", "status": "up_to_date", "executed": False,
            "series": spec["series"], "database": spec["database"], "mode": spec.get("mode", "local"),
            "selection": source, "addons": [], "command": [],
            "runtime_validation": "not-run",
        }

    cmd = _upgrade_command(root, spec, addons)
    base_res = {
        "action": "upgrade", "series": spec["series"], "database": spec["database"],
        "mode": spec.get("mode", "local"), "selection": source, "addons": addons,
        "command": cmd,
    }
    if not run or dry_run:
        return {**base_res, "ok": True, "status": "preview", "executed": False,
                "dry_run": bool(dry_run), "runtime_validation": "not-run"}

    cwd = root if spec.get("mode") == "docker" else Path(spec["source"])
    rc, stdout, stderr = _exec_cmd(cmd, cwd=cwd, timeout=300)
    tail = (stderr or stdout or "").splitlines()[-15:]
    return {
        **base_res,
        "ok": rc == 0,
        "status": "completed" if rc == 0 else "failed",
        "executed": True,
        "returncode": rc,
        "output_tail": tail,
        "runtime_validation": "local-run" if rc == 0 else "failed",
    }


def _parse_po(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Archivo PO inválido o con enlace simbólico: {path.name}.")
    if path.stat().st_size > MAX_PO_BYTES:
        raise ValueError(f"Archivo PO demasiado grande: {path.name}.")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    entries = translated = untranslated = fuzzy = 0
    seen_ids: set[str] = set()
    duplicates: list[str] = []

    current_id: list[str] | None = None
    current_str: list[str] | None = None
    current_fuzzy = False
    state = ""

    def flush() -> None:
        nonlocal entries, translated, untranslated, fuzzy, current_id, current_str, current_fuzzy
        if current_id is None:
            return
        msgid = "".join(current_id)
        msgstr = "".join(current_str or [])
        if msgid:  # Skip PO header entry (empty msgid)
            entries += 1
            if msgid in seen_ids:
                duplicates.append(msgid[:60])
            else:
                seen_ids.add(msgid)
            if current_fuzzy:
                fuzzy += 1
            if msgstr:
                translated += 1
            else:
                untranslated += 1
        current_id = None
        current_str = None
        current_fuzzy = False

    def unquote(raw: str) -> str:
        raw = raw.strip()
        if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"':
            return raw[1:-1]
        return ""

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush()
            state = ""
            continue
        if stripped.startswith("#,") and "fuzzy" in stripped:
            current_fuzzy = True
        elif stripped.startswith("msgid "):
            flush()
            current_id = [unquote(stripped[6:])]
            current_str = []
            state = "id"
        elif stripped.startswith("msgstr "):
            current_str = [unquote(stripped[7:])]
            state = "str"
        elif stripped.startswith('"'):
            if state == "id" and current_id is not None:
                current_id.append(unquote(stripped))
            elif state == "str" and current_str is not None:
                current_str.append(unquote(stripped))
    flush()
    return {
        "file": path.name,
        "entries": entries,
        "translated": translated,
        "untranslated": untranslated,
        "fuzzy": fuzzy,
        "duplicate_msgids": len(duplicates),
    }


def maintain_i18n(project: Path, *, addon: str = "", lang: str = "", strict: bool = False) -> dict:
    root = Path(project).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Indica una carpeta de proyecto o addon existente.")
    if addon and not MODULE_RE.fullmatch(addon):
        raise ValueError("Nombre técnico de --addon inválido.")
    if lang and not LANG_RE.fullmatch(lang):
        raise ValueError("Código de idioma --lang inválido (ej. es o es_ES).")

    scan_dir = root / "addons/custom" if (root / MARKER).is_file() and (root / "addons/custom").is_dir() else root
    scan = inspect_project(scan_dir, _review=True)
    addons = scan["addons"]
    if addon:
        addons = [a for a in addons if a["name"] == addon]
        if not addons:
            raise ValueError(f"No se encontró el addon '{addon}' en {scan_dir}.")

    reports = []
    findings: list[dict] = []
    for item in addons:
        folder = scan_dir / item["path"]
        i18n_dir = folder / "i18n"
        po_files = []
        if i18n_dir.is_symlink():
            findings.append(dict(rule="i18n.symlink", severity="error", file=f"{item['name']}/i18n",
                                 line=None, message="Carpeta i18n no puede ser un enlace simbólico."))
            continue
        if i18n_dir.is_dir():
            for po in sorted(i18n_dir.glob("*.po")):
                stats = _parse_po(po)
                po_files.append(stats)
                if stats["duplicate_msgids"]:
                    findings.append(dict(rule="i18n.duplicate_msgid", severity="error",
                                         file=f"{item['name']}/i18n/{po.name}", line=None,
                                         message=f"{stats['duplicate_msgids']} entradas msgid duplicadas."))
                if stats["untranslated"]:
                    findings.append(dict(rule="i18n.untranslated", severity="warning",
                                         file=f"{item['name']}/i18n/{po.name}", line=None,
                                         message=f"{stats['untranslated']} cadenas sin traducir."))
                if stats["fuzzy"]:
                    findings.append(dict(rule="i18n.fuzzy", severity="warning",
                                         file=f"{item['name']}/i18n/{po.name}", line=None,
                                         message=f"{stats['fuzzy']} traducciones marcadas como fuzzy."))
        if lang and not (i18n_dir / f"{lang}.po").is_file():
            findings.append(dict(rule="i18n.missing_lang", severity="warning",
                                 file=f"{item['name']}/i18n/{lang}.po", line=None,
                                 message=f"Falta archivo de traducción para idioma '{lang}'."))
        reports.append({"addon": item["name"], "has_pot": (i18n_dir / f"{item['name']}.pot").is_file(),
                        "po_files": po_files})

    errors = sum(f["severity"] == "error" for f in findings)
    warnings = len(findings) - errors
    ok = not errors and (not strict or not warnings)
    return {
        "ok": ok,
        "action": "i18n",
        "addons_checked": len(reports),
        "reports": reports,
        "findings": findings,
        "errors": errors,
        "warnings": warnings,
        "runtime_validation": "not-run",
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_snapshot(snapshot_dir: Path) -> dict:
    folder = Path(snapshot_dir).expanduser()
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Indica una carpeta de snapshot local sin enlaces simbólicos.")
    folder = folder.resolve()
    manifest_path = folder / SNAPSHOT_MANIFEST
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError(f"Falta {SNAPSHOT_MANIFEST} en {folder}.")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema") != 1
            or not isinstance(data.get("files"), dict) or not data["files"]):
        raise ValueError(f"Formato inválido en {SNAPSHOT_MANIFEST}.")

    findings: list[dict] = []
    verified = 0
    has_db = False
    has_filestore = False
    for name, expected_sha in data["files"].items():
        pure = PurePosixPath(str(name))
        if pure.is_absolute() or ".." in pure.parts or len(pure.parts) != 1:
            findings.append(dict(rule="snapshot.path", severity="error", file=str(name), line=None,
                                 message="Nombre de archivo inválido en el manifiesto del respaldo."))
            continue
        target = folder / pure.name
        if target.is_symlink() or not target.is_file():
            findings.append(dict(rule="snapshot.missing", severity="error", file=pure.name, line=None,
                                 message="Falta archivo declarado o es un enlace simbólico."))
            continue
        actual = _sha256_file(target)
        if actual != expected_sha:
            findings.append(dict(rule="snapshot.checksum", severity="error", file=pure.name, line=None,
                                 message="Huella SHA-256 no coincide; el respaldo puede estar corrupto."))
            continue
        verified += 1
        if pure.name.endswith((".dump", ".sql")):
            has_db = True
        if "filestore" in pure.name:
            has_filestore = True

    if not (has_db and has_filestore):
        findings.append(dict(rule="snapshot.incomplete_pair", severity="error", file=SNAPSHOT_MANIFEST, line=None,
                             message="Un respaldo coherente de Odoo requiere tanto el volcado de BD como el filestore."))

    errors = sum(f["severity"] == "error" for f in findings)
    return {
        "ok": not errors,
        "action": "snapshot-verify",
        "path": str(folder),
        "database": data.get("database"),
        "series": data.get("series"),
        "verified_files": verified,
        "findings": findings,
        "errors": errors,
        "warnings": len(findings) - errors,
        "runtime_validation": "not-run",
    }


def maintain_snapshot(project: Path, *, output: Path | None = None, verify: Path | None = None,
                      dry_run: bool = False) -> dict:
    if verify is not None:
        return verify_snapshot(verify)
    root, spec = _workspace_spec(project)
    db = spec["database"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ")
    dest = (output.expanduser() if output else root / "backups" / f"snapshot-{db}-{stamp}")
    if dest.is_symlink() or dest.parent.is_symlink():
        raise ValueError("El destino del respaldo no puede incluir enlaces simbólicos.")
    dest_resolved = dest.resolve()
    if output is None and not dest_resolved.is_relative_to(root):
        raise ValueError("Destino de respaldo fuera del proyecto.")

    dump_name = f"{db}.dump"
    fs_name = f"{db}-filestore.tar.gz"
    if spec.get("mode") == "docker":
        steps = [
            ["docker", "compose", "-p", spec["project"], "-f", str(root / "compose.yaml"),
             "exec", "-T", "db", "pg_dump", "-U", "odoo", "-Fc", db],
            ["docker", "compose", "-p", spec["project"], "-f", str(root / "compose.yaml"),
             "exec", "-T", "odoo", "tar", "-czf", "-", "-C", "/var/lib/odoo/filestore", db],
        ]
    else:
        steps = [
            ["pg_dump", "-h", spec["pg_host"], "-p", str(spec["pg_port"]), "-U", db, "-Fc",
             "-f", str(dest_resolved / dump_name), db],
            ["tar", "-czf", str(dest_resolved / fs_name), "-C", str(root / "data/filestore"), db],
        ]

    return {
        "ok": True,
        "action": "snapshot",
        "status": "preview",
        "dry_run": bool(dry_run),
        "executed": False,
        "series": spec["series"],
        "database": db,
        "mode": spec.get("mode", "local"),
        "target_dir": str(dest_resolved),
        "artifacts": [dump_name, fs_name, SNAPSHOT_MANIFEST],
        "steps": steps,
        "verify_command": f"odoo-dev maintain snapshot --verify {dest_resolved}",
        "note": "Respaldar siempre BD y filestore en el mismo corte y verificar las huellas SHA-256 con --verify antes de confiar en la copia.",
        "runtime_validation": "not-run",
    }


def write_snapshot_manifest(folder: Path, *, database: str, series: str) -> Path:
    """Create a SHA-256 manifest for a completed local DB + filestore snapshot folder."""
    folder = Path(folder).expanduser()
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Carpeta de snapshot inválida.")
    files = {}
    for item in sorted(folder.iterdir()):
        if item.name == SNAPSHOT_MANIFEST or item.is_symlink() or not item.is_file():
            continue
        files[item.name] = _sha256_file(item)
    payload = {
        "schema": 1,
        "database": database,
        "series": series,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "files": files,
    }
    dest = folder / SNAPSHOT_MANIFEST
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=folder, delete=False) as tmp:
        json.dump(payload, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
        staged = Path(tmp.name)
    staged.replace(dest)
    return dest


def configure(parser) -> None:
    subs = parser.add_subparsers(dest="maintain_action")

    upg = subs.add_parser("upgrade", help="Detectar módulos cambiados y preparar/ejecutar actualización -u selectiva.")
    upg.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    upg.add_argument("--base", default="HEAD", help="Referencia Git base para detectar módulos modificados.")
    upg.add_argument("--addons", default="", help="Lista explícita de addons separados por coma.")
    upg.add_argument("--run", action="store_true", help="Ejecutar la actualización en el workspace local.")

    tr = subs.add_parser("i18n", help="Auditar archivos i18n/*.po (sin traducir, fuzzy, msgid duplicados, idioma faltante).")
    tr.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    tr.add_argument("--addon", default="", help="Limitar al nombre técnico de un addon.")
    tr.add_argument("--lang", default="", help="Comprobar que existe i18n/<lang>.po (ej. es).")
    tr.add_argument("--strict", action="store_true", help="Fallar también ante cadenas sin traducir o fuzzy.")

    snap = subs.add_parser("snapshot", help="Planificar respaldo coordinado BD + filestore o verificar huellas SHA-256.")
    snap.add_argument("path", type=Path, nargs="?", default=Path.cwd())
    snap.add_argument("--output", type=Path, default=None, help="Carpeta destino para el respaldo local.")
    snap.add_argument("--verify", type=Path, default=None, help="Verificar huellas SHA-256 de una carpeta de respaldo.")


def execute(args) -> dict:
    op = getattr(args, "maintain_action", None)
    if not op or op == "i18n":
        return maintain_i18n(getattr(args, "path", Path.cwd()),
                             addon=getattr(args, "addon", ""),
                             lang=getattr(args, "lang", ""),
                             strict=getattr(args, "strict", False))
    if op == "upgrade":
        return maintain_upgrade(args.path, base=args.base, addons_csv=args.addons,
                                run=args.run, dry_run=args.dry_run)
    if op == "snapshot":
        return maintain_snapshot(args.path, output=args.output, verify=args.verify, dry_run=args.dry_run)
    raise ValueError("Subcomando de maintain desconocido.")
