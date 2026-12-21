"""Export a standalone native Odoo addon without configuring any live server."""
from pathlib import Path

from .sources import series
from .workflows import FLOWS, STEPS, TAIL

NAME = "odoo_dev_guard"


def export_guard(directory, version, *, dry_run=False):
    target = series(version)
    if target not in {"17.0", "18.0", "19.0"}:
        raise ValueError("El asistente de Aplicaciones cubre las vistas revisadas de Odoo 17, 18 y 19.")
    src = Path(__file__).parent
    manifest = {
        "name": "Odoo Dev · Verificación de instalación",
        "version": target + ".1.0.0", "depends": ["base"], "license": "LGPL-3",
        "summary": "Selección de flujo y comprobación previa al activar módulos desde Aplicaciones",
        "data": ["security/ir.model.access.csv", "views/guard.xml"], "installable": True,
    }
    files = {
        "__manifest__.py": repr(manifest) + "\n",
        "__init__.py": "from . import wizard\n",
        "checksums.py": (src / "checksums.py").read_text(encoding="utf-8"),
        "profiles.py": f"FLOWS = {FLOWS!r}\nSTEPS = {STEPS!r}\nTAIL = {TAIL!r}\n",
        "tests/__init__.py": "from . import test_guard\n",
        "security/ir.model.access.csv": (
            "id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
            "access_odoo_dev_setup,Dev setup,model_odoo_dev_setup,base.group_system,1,1,1,1\n"),
    }
    for name in ("wizard.py", "views/guard.xml", "tests/test_guard.py"):
        files[name] = (src / "guard_files" / (Path(name).name + ".in")).read_text(encoding="utf-8")
    root = Path(directory).expanduser().resolve() / NAME
    if dry_run:
        if root.exists():
            raise ValueError("El destino ya existe.")
        return {"path": str(root), "series": target, "installed": False, "files": sorted(files)}
    root.mkdir(parents=True)
    for name, text in files.items():
        file = root / name
        file.parent.mkdir(exist_ok=True, parents=True)
        with file.open("x", encoding="utf-8") as out:
            out.write(text)
    return {"path": str(root), "series": target, "installed": False, "next": "Configurar el entorno y probar en una base aislada."}
