"""Versioned local recipes and preview-bound changes to managed guides."""
from hashlib import sha256
import json
import re

from ..access import allowed
from ..inventory import read_source
from ..skill_install import BUNDLED
from ..validate import validate_catalog
from . import engine


def packs(store):
    """Read versioned declarative extensions. Only approved read operations are addressable."""
    directory = store.home / "extensions"
    if directory.is_symlink():
        return {}
    found = {}
    for path in sorted(directory.glob("*.json"))[:40]:
        try:
            item = json.loads(read_source(path))
            if (not isinstance(item, dict) or item.get("action") not in ("search", "plan", "web")
                    or not re.fullmatch(r"\d+\.\d+\.\d+", str(item.get("version", "")))
                    or not all(isinstance(item.get(k), str) and 0 < len(item[k]) <= length
                               for k, length in (("label", 60), ("task", 500)))):
                continue
            found[path.stem] = {k: item[k] for k in ("label", "version", "action", "task")}
        except (ValueError, OSError, TypeError):
            continue
    return found


def prepare_updates(store, apply=False, *, preview=None):
    inventory = validate_catalog()
    if inventory["errors"]:
        raise ValueError("Integridad del catálogo pendiente. No se aplicaron cambios.")
    new = packs(store)
    previous = store.get("extensions", {})
    updates = {}
    for name, entry in new.items():
        if name not in previous or tuple(map(int, entry["version"].split("."))) > tuple(
                map(int, previous[name]["version"].split("."))):
            updates[name] = entry
    if apply and not allowed("update"):
        raise PermissionError("Solo mantenimiento puede aplicar actualizaciones.")
    result = engine.execute("update")
    bundled = sha256(BUNDLED.read_bytes()).hexdigest()
    token = sha256(json.dumps([bundled, updates, previous, result], sort_keys=True).encode()).hexdigest()
    if apply:
        if preview != token:
            raise ValueError("La selección cambió o falta la vista previa. Revisa de nuevo con 20.")
        if not result["ok"]:
            raise ValueError("Hay copias en conflicto. No se aplicaron cambios.")
        result = engine.execute("update", apply=True, expected={"results": result["results"], "bundle": bundled})
    if apply and result["ok"]:
        store.put("extensions", {**previous, **updates})
    return {"inventory": inventory, "bundle": bundled, "updates": updates,
            "result": result, "preview": token}
