"""Delivery evidence for guided sessions. No automated approval."""
from dataclasses import dataclass

from ..checksums import tree_hash
from ..sources import resolve_source
from . import engine
from .context import Project, project_at


@dataclass(frozen=True)
class DeliveryResult:
    status: str
    data: dict
    metrics: dict


def review_delivery(project: Project, store, previous="", *, impact_only=False):
    folder, version = project.addons, project.version
    before = project_at(previous).addons if previous else None
    if before == folder or (impact_only and not before):
        raise ValueError("Indica una copia anterior diferente.")
    metrics = {"scope": "comparación" if before else "estado actual"}
    if impact_only:
        metrics.update(revision=tree_hash(folder)[:16], baseline=tree_hash(before)[:16])
        data = engine.read("impact", folder, version, before=before)
        metrics["cambios"] = len(data["changes"])
        return DeliveryResult("compared", data, metrics)
    source = store.get("source:" + version, "")
    try:
        resolve_source(version, source)
    except (OSError, ValueError):
        metrics["entrega"] = "fuentes pendientes"
        return DeliveryResult("missing_source", {}, metrics)
    data = engine.read("assess", folder, version, before=before or "", source=source, detailed=True)
    metrics.update(revision=data["candidate"][:16], baseline=(data["baseline"] or "")[:16],
                   riesgo=data["risk"], entrega="bloqueada")
    return DeliveryResult("blocked", data, metrics)
