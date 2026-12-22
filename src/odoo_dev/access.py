"""Local write policy. Operating-system permissions remain authoritative."""
import os

CAPABILITIES = {
    "reader": frozenset(),
    "developer": frozenset({"create", "install"}),
    "maintainer": frozenset({"create", "install", "update"}),
}


def allowed(capability):
    return capability in CAPABILITIES.get(os.getenv("ODOO_WORKBENCH_ROLE", "developer"), ())


def require(capability):
    if not allowed(capability):
        if capability == "update":
            raise PermissionError("Solo mantenimiento puede aplicar actualizaciones.")
        raise PermissionError("El acceso actual no permite esta escritura.")
