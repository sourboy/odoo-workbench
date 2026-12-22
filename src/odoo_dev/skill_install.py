"""Publish only the bundled agent entry point. Never copy a workspace or a registry."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

# (personal, project)
AGENTS = {
    "agents": (".agents", ".agents"),
    "codex": (".agents", ".agents"),
    "kiro": (".kiro", ".kiro"),
    "antigravity": (".gemini/config", ".agents"),
    "claude": (".claude", ".claude"),
    "copilot": (".copilot", ".github"),
}
BUNDLED = Path(__file__).with_name("odoo-dev") / "SKILL.md"
MARK = b"\n<!-- odoo-dev sha256="


def _managed(body):
    return body + MARK + hashlib.sha256(body).hexdigest().encode("ascii") + b" -->\n"


def install_skill(agent, *, local=False, update=False, dry_run=False, expected=None):
    base = (Path.cwd() if local else Path.home()).resolve()
    folder = base / AGENTS[agent][int(local)] / "skills" / "odoo-dev"
    destination = folder / "SKILL.md"
    info = {"ok": True, "agent": agent, "local": local, "path": str(destination), "dry_run": dry_run}
    try:
        resolved = destination.resolve()
    except RuntimeError as exc:
        raise ValueError("El destino contiene un ciclo de enlaces. Revisa la carpeta de skills.") from exc
    if resolved == BUNDLED.resolve():
        return {**info, "status": "linked"}
    if resolved != destination or destination.is_symlink():
        raise ValueError("El destino incluye un enlace externo. Revisa la instalación existente.")
    bundled = BUNDLED.read_bytes()
    content = _managed(bundled)
    if expected is not None and hashlib.sha256(bundled).hexdigest() != expected["bundle"]:
        raise ValueError("Cambió la guía integrada. Vuelve a revisar.")
    exists = destination.exists()
    if expected is not None and not exists:
        raise ValueError("El destino cambió. Vuelve a revisar.")
    if exists:
        if not destination.is_file() or destination.stat().st_size > 131072:
            raise ValueError("Destino de skill incompatible.")
        old = destination.read_bytes()
        if expected is not None and hashlib.sha256(old).hexdigest() != expected["previous_digest"]:
            raise ValueError("El destino cambió. Vuelve a revisar.")
        if old == content:
            return {**info, "status": "current"}
        if _managed(old.rpartition(MARK)[0]) != old:
            raise ValueError("Skill propia o editada. Se conservó intacta. Compara con odoo-dev instructions.")
        if not update:
            raise ValueError("Hay una versión anterior. Usa --update --dry-run para comprobar la actualización.")
    if dry_run:
        return {**info, "status": "would_update" if exists else "would_install",
                "previous_digest": hashlib.sha256(old).hexdigest() if exists else None}
    from .access import require
    require("update" if exists else "install")
    folder.mkdir(parents=True, exist_ok=True)
    # Publish an entire file or nothing. Never replace an untracked installation.
    with NamedTemporaryFile(dir=folder, delete=False) as tmp:
        staged = Path(tmp.name)
        tmp.write(content)
    try:
        if exists:
            if destination.is_symlink() or destination.read_bytes() != old:
                raise ValueError("La skill cambió durante la instalación. Revisa el destino.")
            staged.replace(destination)
        else:
            os.link(staged, destination)
    finally:
        staged.unlink(missing_ok=True)
    return {**info, "status": "updated" if exists else "installed"}


# IDE configuration directories are hints, not proof that an agent is running.
CLIENTS = {
    "codex": (".codex", "codex"), "claude": (".claude", "claude"),
    "copilot": (".copilot", "copilot"), "kiro": (".kiro", "kiro-cli"),
    "antigravity": (".gemini/antigravity", "agy"),
}


def detect_clients():
    """Inspect directory names and PATH only. Do not open or modify client settings."""
    from shutil import which
    home = Path.home()
    return [name for name, (folder, binary) in CLIENTS.items()
            if (home / folder).is_dir() or which(binary) or (home / AGENTS[name][0] / "skills/odoo-dev").is_dir()]


def destinations(names, local):
    unique = {}
    for name in names:
        unique.setdefault(AGENTS[name][int(local)], name)
    return list(unique.values())


def sync_skills(names=(), *, local=False, apply=False, existing_only=False, update=False, expected=None):
    """Preview the entire selection before writing. Only managed copies qualify for automatic updates."""
    from .access import require
    if apply and existing_only:
        require("update")
    base = (Path.cwd() if local else Path.home()).resolve()
    targets = destinations(names or AGENTS, local)
    if existing_only:
        targets = [name for name in targets if
                   (base / AGENTS[name][int(local)] / "skills/odoo-dev/SKILL.md").is_file()]
    approved = {}
    if expected is not None:
        approved = {r["agent"]: r for r in expected["results"]}
        if set(approved) != set(targets):
            raise ValueError("Cambió la lista de destinos. Vuelve a revisar.")
    def check(name, preview):
        try:
            if expected is not None and not preview:
                row = approved[name]
                if row["status"] != "would_update":
                    return row
                return install_skill(name, local=local, update=True,
                                     expected={**row, "bundle": expected["bundle"]})
            return install_skill(name, local=local, dry_run=preview, update=update or existing_only)
        except (OSError, ValueError) as exc:
            return {"agent": name, "ok": False, "status": "conflict", "error": str(exc)}
    results = [check(name, True) for name in targets]
    if expected is not None and results != expected["results"]:
        raise ValueError("Cambió el contenido previsto. Revisa los destinos.")
    if apply and all(row["ok"] for row in results):
        results = [check(name, False) for name in targets]
    return {"ok": all(row["ok"] for row in results), "local": local,
            "status": "empty" if not targets else "applied" if apply and all(row["ok"] for row in results)
            else "preview", "results": results}
