"""Manual acceptance checks derived from preflight. No execution or approval."""


def _sample(items):
    """Only show short examples. The full scope remains in the structured report."""
    names = sorted({str(item) for item in items if item})
    return ", ".join(" ".join(name.split())[:80] for name in names[:3]) + (" …" if len(names) > 3 else "")


def acceptance_cases(result):
    cases = []

    def add(key, action, expected):
        cases.append({"id": key, "action": action, "expected": expected, "status": "pending"})

    areas = {row["area"] for row in result.get("findings", [])}
    required = set(result.get("required_evidence", []))
    if "filestore" in areas:
        add("filestore-restore", "En una copia aislada, abrir adjuntos antes y después de restaurar base y filestore.",
            "Coinciden contenido, vínculo y acceso esperado.")
    if result.get("previous_series"):
        add("migration", "Migrar una copia y repetir el proceso de recuperación previsto.",
            "Se conservan relaciones, saldos y adjuntos sin duplicados ni pérdida de datos.")
    elif areas & {"database", "recompute"}:
        add("data-integrity", "Comparar registros y totales en una copia antes y después de actualizar el módulo.",
            "No hay pérdidas ni diferencias fuera del cambio previsto.")
    if areas & {"volume", "recompute"} or "load" in required:
        sparse = any(row.get("rule") == "orm.sparse_range" for row in result.get("findings", []))
        sample = ("Comparar lotes del mismo tamaño con claves contiguas y dispersas. "
                  if sparse else "Repetir un lote si aplica. ")
        add("volume-bound", sample + "Medir filas, memoria pico, duración y bloqueos con carga representativa.",
            "Los resultados concilian sin duplicados y respetan el presupuesto operativo acordado.")
    if "security" in areas or "permissions" in required:
        add("permissions", "Repetir la operación con dos roles y cambiar de compañía.",
            "El rol autorizado ve el conjunto permitido. El otro no puede leerlo ni modificarlo.")
    if result.get("unresolved"):
        names = _sample(f"{r['model']}.{r['name']}" for r in result["unresolved"])
        add("pending-references", f"Comprobar cada referencia pendiente en el registro de su serie. Muestra de nombres en revisión · {names}",
            "Cada referencia se resuelve con las dependencias instaladas o se corrige y se vuelve a probar.")
    reports = result.get("reports", {})
    if reports or "render" in required:
        targets = _sample(path for files in reports.values() for path in files)
        add("consumer-reports", "Generar los reportes con los mismos filtros y fecha de corte." + (f" Muestra · {targets}" if targets else ""),
            "Importes y filas concilian por compañía y moneda. El formato y los permisos se conservan.")
    chains = result.get("impact_chains", {})
    consumers = _sample([name for name, chain in chains.items() if len(chain) > 1]
                        + [hit.get("consumer") for hit in result.get("references", [])])
    symbols = _sample(hit.get("symbol") for hit in result.get("references", []))
    if consumers or symbols:
        add("contract-consumers", "Repetir el flujo de cada consumidor tras actualizar juntos los módulos."
            + (f" Muestra · {consumers}" if consumers else "") + (f" · {symbols}" if symbols else ""),
            "Los contratos se resuelven y el resultado funcional coincide con el esperado.")
    elif "regression" in required:
        add("regression", "Ejecutar la misma prueba sobre la base y sobre el candidato en entornos aislados.",
            "La base reproduce el defecto y el candidato lo corrige sin alterar el caso de control.")
    if result.get("ui_files") or "ux" in required:
        add("user-flow", "Desde el menú con un rol real, guardar y reabrir usando teclado y pantalla estrecha.",
            "Se conserva el estado esperado y los errores permiten corregir la entrada.")
    return cases
