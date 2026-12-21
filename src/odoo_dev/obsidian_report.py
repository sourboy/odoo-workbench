"""Produce an anonymous, idempotent checklist in an explicitly selected private vault."""
import hashlib
import os
from pathlib import Path

from .guidance import SUPPORTED

_RECOMMENDATIONS = {
    "security": "Revisar ir.model.access.csv, reglas de registro y grupos de los métodos públicos.",
    "permissions": "Probar operaciones permitidas y denegadas por rol y compañía.",
    "tests": "Probar instalación, actualización y regresión en una copia limpia.",
    "source": "Verificar dependencias, manifiesto y API en la rama instalada.",
    "storage": "Simular una interrupción y verificar los adjuntos desde una transacción nueva.",
    "load": "Medir memoria y consultas por lote con datos representativos.",
    "impact": "Buscar consumidores de los contratos modificados y probarlos juntos.",
    "release": "Comprobar que la evidencia firmada corresponde al candidato.",
    "review": "Corregir los errores estáticos y repetir la revisión.",
    "restore": "Restaurar base de datos y filestore al mismo corte y verificar integridad.",
    "report": "Conciliar importes del reporte por compañía, moneda y fecha.",
    "ux": "Validar el flujo desde el menú en pantalla estrecha con usuarios de prueba.",
    "database": "Limitar filas afectadas y ensayar la reanudación de lotes.",
    "debug": "Reproducir el fallo y verificar un control sano en el mismo entorno.",
}


def _content(report):
    def count(data, name):
        n = data.get(name)
        return n if type(n) is int and n >= 0 else 0

    def select(value, choices):
        return value if isinstance(value, str) and value in choices else "desconocido"

    series = select(report.get("series"), {f"{v}.0" for v in SUPPORTED})
    risk = select(report.get("risk"), {"low", "medium", "high", "critical"})
    cov, security, graph = (report.get(k, {}) for k in ("coverage", "security", "graph"))
    actions = {(a["priority"], a["code"]) for a in report.get("actions", [])
               if a.get("priority") in ("P0", "P1", "P2") and a.get("code") in _RECOMMENDATIONS}
    lines = [f"# Revisión de Odoo {series}", "", f"[[Odoo {series}]] · [[Control de calidad]] · Riesgo {risk}", "",
             f"- {count(cov, 'with_tests')}/{count(cov, 'addons')} módulos con archivos de pruebas.",
             "- Pruebas en Odoo sin ejecutar en este análisis. Entrega pendiente de CI.",
             f"- Seguridad · {count(security, 'errors')} errores y {count(security, 'warnings')} avisos.",
             f"- Grafo · {count(graph, 'nodes')} nodos y {count(graph, 'edges')} relaciones.",
             "", "## Verificaciones pendientes", ""]
    lines.extend(f"- [ ] **{pri}** · {_RECOMMENDATIONS[code]}" for pri, code in sorted(actions))
    return series, "\n".join(lines) + "\n"


def publish_note(vault, report):
    root = Path(vault).expanduser().absolute()
    marker = root / ".obsidian"
    if not marker.is_dir() or marker.is_symlink() or root.is_symlink():
        raise ValueError("Se requiere una bóveda Obsidian existente sin enlaces.")
    root = root.resolve()
    if any((p / ".git").exists() for p in (root, *root.parents)):
        raise ValueError("La bóveda debe estar fuera de Git.")
    series, content = _content(report)
    digest = hashlib.sha256(content.encode()).hexdigest()[:16]
    name = f"Odoo {series} - revisión {digest}.md"
    target = root / name
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if (target.is_symlink() or not target.is_file() or target.stat().st_size != len(content.encode())
                or target.read_bytes() != content.encode()):
            raise ValueError("El destino ya existe y no coincide. Se conserva sin cambios.") from None
        return {"created": False, "note": name}
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(content)
    return {"created": True, "note": name}
