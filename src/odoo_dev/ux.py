"""Versioned field registry evidence and task-oriented native view recommendations."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from .guidance import normalize

# These are suggestions for an operator, not a declaration of every view allowed by Odoo.
PURPOSE = {
    "radio": "Pocas opciones excluyentes, con etiquetas visibles y espacio suficiente.",
    "statusbar": "Etapa en la cabecera. Valida las transiciones en el servidor.",
    "badge": "Estado corto con texto legible incluso sin color.",
    "monetary": "Importe y moneda. Incluye la moneda en la vista y evita sumar divisas distintas.",
    "many2many_tags": "Pocas etiquetas reconocibles. Para mucha relación usa un detalle paginado.",
    "priority": "Prioridad ordenada. Comprueba qué usuarios pueden cambiarla.",
    "remaining_days": "Vencimiento relativo. Conserva la fecha exacta en el detalle.",
    "relative_date": "Fecha relativa. Conserva la fecha exacta en el detalle.",
    "selection_badge": "Elección entre pocas alternativas visibles.",
    "badges_selection": "Elección entre pocos valores de una selección.",
    "badges_many2one": "Relación con muy pocas opciones. Evita cargar catálogos grandes.",
    "progressbar": "Progreso con máximo conocido. Comunica el valor sin depender del color.",
    "statinfo": "Dato dentro de un botón estadístico. Respeta permisos y mide el coste del contador.",
    "image": "Miniatura optimizada. Evita descargar originales en listados.",
    "email": "Dirección de correo con acción nativa.",
    "phone": "Número de teléfono accionable.",
    "url": "Enlace identificable y con destino de confianza.",
    "boolean_toggle": "Opción reversible de bajo riesgo. No sustituye una aprobación.",
    "percentage": "Proporción. Comprueba que 0,25 represente 25 % y verifica el redondeo.",
    "float_time": "Duración decimal en horas. Comprueba que 1,5 se muestre como 01:30.",
    "handle": "Orden manual en una lista pequeña con secuencia persistente y permiso de escritura.",
}
VIEWS = ("list", "form", "kanban", "calendar", "pivot", "graph", "search", "wizard")
LABELS = dict(zip(VIEWS, ("Lista", "Formulario", "Kanban", "Calendario", "Pivot", "Gráfico", "Búsqueda", "Asistente")))
LAYOUT = {
    "list": "Identificador y contraparte a la izquierda, fechas y cifras comparables a la derecha, estado legible al final. Oculta columnas secundarias con optional.",
    "form": "Cabecera con acción principal según estado, título reconocible y dos grupos breves. Detalles y líneas debajo. Seguimiento solo si aporta al trabajo.",
    "kanban": "Agrupa por una etapa real. Tarjeta con título, responsable y próxima acción. Permite arrastrar solo cuando la transición sea válida.",
    "calendar": "Fecha inicial y duración o fin. Usa un título breve, distingue al responsable y prueba la zona horaria y los solapamientos.",
    "pivot": "Filas por dimensión de negocio, columnas por periodo y medidas agregables. Acota el intervalo antes de abrir el detalle.",
    "graph": "Una medida con unidad, periodo y una sola segmentación inicial. Ofrece el detalle filtrado y concilia con el origen.",
    "search": "Búsqueda por identificador y contraparte. Agrupa filtros de estado, fecha y responsable. Usa dominios del servidor para restricciones permanentes.",
    "wizard": "Formulario breve con valores predeterminados y resumen del alcance. Pie con una acción primaria y Cancelar. Si tarda, devuelve un trabajo consultable.",
}
# module -> menu, daily fields, filter suggestions, native widget candidates
PROFILES = {
    "account": ("Contabilidad", "Documento, empresa, vencimiento, saldo, moneda y estado de pago",
                "Pendientes, vencidos, compañía y periodo", "badge monetary remaining_days"),
    "sale": ("Ventas", "Pedido, cliente, comercial, fecha, total y estado",
             "Mis presupuestos, pendientes y fecha", "badge monetary remaining_days"),
    "crm": ("CRM", "Oportunidad, cliente, importe, responsable y próxima actividad",
            "Mi equipo, sin actividad y cierre previsto", "priority monetary many2many_tags remaining_days"),
    "project": ("Proyecto", "Tarea, responsable, fecha límite, prioridad y avance",
                "Mis tareas, pendientes y vencidas", "priority remaining_days many2many_tags progressbar"),
    "stock": ("Inventario", "Producto, origen, destino, cantidad, unidad y estado",
              "Almacén, pendientes y excepciones", "badge priority"),
    "base": ("Contactos", "Nombre, empresa, teléfono, correo y etiquetas",
             "Empresa, persona y etiquetas", "phone email many2many_tags image url"),
    "generic": ("Aplicación relacionada", "Referencia, nombre y datos necesarios para decidir",
                "Referencia y filtros de trabajo reales", "badge"),
}
WORK = {
    "account": "Separa estado del documento y situación de cobro. Pon saldo y vencimiento juntos. Reserva contabilizar y revertir para acciones autorizadas.",
    "sale": "Cliente y vigencia arriba, líneas en el centro y totales al pie. Muestra entrega y facturación por separado.",
    "crm": "Destaca la oportunidad y la próxima actividad. Debajo coloca cliente y valor previsto. Deja responsable y prioridad a la vista.",
    "project": "Título y responsable primero. Resalta el próximo plazo. Lleva subtareas y partes de horas al detalle.",
    "stock": "Presenta origen y destino en orden de recorrido, cantidad junto a unidad y lote cuando corresponda. Prueba el flujo con escáner.",
    "base": "Prioriza identidad y medio de contacto. Separa direcciones y datos administrativos. Deja la foto como información secundaria.",
    "generic": "Identifica qué pregunta debe responder el usuario y deja el dato que la resuelve junto a la acción.",
}


@lru_cache(maxsize=1)
def catalog():
    return json.loads(Path(__file__).with_name("widget_catalog.json").read_text(encoding="utf-8"))["series"]


def _module(query):
    # A technical model is stronger evidence than words such as "customer" or "sale".
    for prefix, module in (("account", "account"), ("stock", "stock"), ("sale", "sale"),
                           ("crm", "crm"), ("project", "project"), ("res.partner", "base")):
        if re.search(r"\b" + re.escape(prefix) + (r"\b" if module == "base" else r"\.\w"), query):
            return module
    for module, pattern in (
        ("account", r"contab\w*|factur\w*|cobr\w*|tesoreria|asientos?|pagos?|account\w*|invoices?"),
        ("crm", r"crm|leads?|oportunidad\w*|pipeline|embudo"),
        ("project", r"proyectos?|tareas?|projects?|tasks?|partes de horas|timesheets?"),
        ("stock", r"inventarios?|stock|almacen\w*|albaran\w*|transferencias?|picking"),
        ("sale", r"ventas?|pedidos?|cotizaci\w*|presupuestos?|sales?|orders?|descuentos?|tarifas?|tarifarios?|pricelists?|promocion\w*|cupon\w*|discounts?"),
        ("base", r"contactos?|clientes?|proveedores?|partners?|contacts?"),
    ):
        if re.search(r"\b(?:" + pattern + r")\b", query):
            return module
    return "generic"


def _view(query, module, operation):
    for name, pattern in (("wizard", r"wizard|asistente|dialogo"), ("calendar", r"agenda|calendario|calendar|citas?"),
                          ("pivot", r"pivot|tabla dinamica"), ("graph", r"grafico|grafica|graph"),
                          ("kanban", r"kanban"), ("form", r"formulario|form"), ("list", r"listado|lista|tree|list"),
                          ("search", r"vista de busqueda|search view")):
        if re.search(r"\b(?:" + pattern + r")\b", query):
            return name
    if operation in {"aggregate", "report", "export"} or re.search(r"\b(reportes?|informes?|dashboard|analitica|report)\b", query):
        return "pivot"
    return "kanban" if module in ("crm", "project") or re.search(r"\b(etapas|stages)\b", query) else "list"


def _link(release, path, line=None):
    remote = path.removeprefix("odoo/") if path.startswith("odoo/addons/") and not path.startswith("odoo/addons/base/") else path
    return f"https://github.com/odoo/odoo/blob/{release['ref']}/{remote}" + (f"#L{line}" if line and release["origin"] == "upstream" else "")


def replacement(key, major, field_type=""):
    if major >= 20:
        if key == "remaining_days":
            return "relative_date"
        if key == "selection_badge":
            return {"selection": "badges_selection", "many2one": "badges_many2one"}.get(field_type, "badges_selection / badges_many2one")
    return {"relative_date": "remaining_days", "badges_selection": "selection_badge",
            "badges_many2one": "radio" if major == 15 else "selection_badge"}.get(key)


def _matches(root, release, key):
    from .inventory import MAX_FILE_BYTES
    # The official package and a Git checkout may place web in different addon roots.
    paths = [key]
    if not key.startswith("odoo/addons/base/"):
        paths.append(key.removeprefix("odoo/") if key.startswith("odoo/") else "odoo/" + key)
    for relative in paths:
        file = root / relative
        if not file.exists():
            continue
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(root):
            return False
        with file.open("rb") as handle:
            data = handle.read(MAX_FILE_BYTES + 1)
        return len(data) <= MAX_FILE_BYTES and sha256(data).hexdigest() == release["files"][key]
    return False


def widget_info(major, name, field_type="", source=None):
    release = catalog()[str(major)]
    item = release["widgets"].get(name)
    if not item:
        return {"name": name, "status": "not_in_catalog", "alternative": replacement(name, major, field_type),
                "reason": "Sin evidencia en esta selección. Revisa el registro, los assets y el addon proveedor."}
    path = item["path"]
    status = "source_reviewed"
    info = {"name": name, "types": item["types"], "purpose": PURPOSE[name], "file": path, "line": item["line"],
            "source": _link(release, path, item["line"]), "sha256": release["files"][path]}
    if source is not None:
        from .sources import resolve_source
        _, root, _ = resolve_source(major, source)
        files = [path]
        if major == 15:
            files = [p for p in release["files"] if p.endswith(".js")]
        elif name == "boolean_toggle":
            files.append(path.replace("boolean_toggle", "boolean"))
        status = "local_match" if all(_matches(root, release, key) for key in files) else "verify_local"
    if field_type and field_type not in item["types"]:
        status = "type_mismatch"
    return dict(info, status=status)


WEBSITE = re.compile(r"\b(sitios? web|paginas? web|website|landing|pagina de inicio|homepage|portal|"
                     r"tema del sitio|tema web|snippets?)\b")


def website_guidance():
    """Public website or portal hints; the backend view plan stays unchanged."""
    return {"reference": "views/odoo_website_design",
            "layout": "Una acción principal por página. Alterna secciones o_cc1 y o_cc2; cierra con o_cc4 u o_cc5.",
            "theme": "Colores en $o-color-palettes y botones, radios y fuentes en $o-website-values-palettes. "
                     "El editor web conserva el control.",
            "audit": "scripts/audit_website.py de views/odoo_website_design sobre el addon o la página guardada.",
            "verify": "Teclado con foco visible, móvil a 375 px, contraste 4,5:1 y modo de edición del sitio.",
            "runtime_validation": "not-run"}


def experience_plan(task, operation, profile, *, view="", widget="", field_type="", source=None):
    query = normalize(task)
    field_type = field_type.strip().lower()
    if WEBSITE.search(query) and not (view or widget or field_type):
        site = website_guidance()
        portal = bool(re.search(r"\bportal\b", query))
        layout = ("Resumen, lista por estado y detalle con acceso solo a los datos del cliente."
                  if portal else "Propuesta de valor, beneficios, prueba social y formulario breve de contacto.")
        return {"module": "website", "view": "portal" if portal else "website",
                "reference": site["reference"], "website": site, "layout": layout,
                "menu": "Portal del cliente" if portal else "Sitio web", "widgets": [],
                "series": profile["version"] if profile else None,
                "status": "guidance" if profile else "missing_series", "runtime_validation": "not-run"}
    module = _module(query)
    journal_items = bool(re.search(r"\b(account\.move\.line|apuntes? contables?|journal items?|movimientos? contables?)\b", query))
    if journal_items:
        module = "account"
    view = "list" if view == "tree" else view or _view(query, module, operation)
    if view not in VIEWS:
        raise ValueError("Elige una vista entre " + ", ".join(VIEWS))
    menu, daily, filters, keys = PROFILES[module]
    if journal_items:
        daily = "Fecha, asiento, cuenta, contraparte, debe, haber y saldo"
        filters = "Compañía, periodo acotado, diario, cuenta y estado del asiento"
        keys = "monetary"
    if view in ("pivot", "graph"):
        menu += " → Informes"
        daily = "Dimensión, periodo, unidad o moneda y medidas conciliables"
        filters = "Compañía y periodo acotado, con acceso al detalle autorizado"
    elif view == "wizard":
        menu += " → Acción contextual"
        daily = "Selección actual, opciones imprescindibles, alcance y resultado previsto"
        filters = "Respeta la selección y vuelve a comprobar permisos al ejecutar"
    elif view == "calendar":
        daily = "Asunto, inicio, fin y responsable o recurso"
        filters = "Periodo visible, responsable y disponibilidad"
    elif view != "search":
        menu += " → Operaciones existentes"
    result = {"reference": "views/odoo_user_experience", "module": module, "view": view,
              "entry_view": LABELS[view] + " · " + LAYOUT[view], "menu": menu, "layout": daily,
              "filters": filters, "widgets": [], "list_root": profile["list_view_root"] if profile else None,
              "feedback": "Éxito breve sin bloquear. Error junto a la tarea. Trabajo largo con estado persistente y resultado recuperable.",
              "verify": "Prueba desde el menú con permisos reales, teclado, pantalla estrecha, datos vacíos, errores y volumen representativo.",
              "performance": "Acota fechas y columnas. Mide contadores, agrupaciones y totales. Evita cargar todos los registros en el navegador.",
              "owl": "Extiende un componente solo si el cliente nativo no resuelve la interacción. Verifica assets, registro y ciclo de vida en esta serie.",
              "runtime_validation": "not-run"}
    if WEBSITE.search(query):
        result["website"] = website_guidance()
    if view in ("list", "kanban", "form"):
        result["arrangement"] = ("Conserva debe y haber contiguos. Separa el importe en divisa y abre el asiento desde la referencia."
                                 if journal_items else WORK[module])
    if module == "account" and view in ("list", "pivot", "graph"):
        result["performance"] += " Concilia por compañía, periodo, moneda y estado. Para históricos masivos evalúa agregados autorizados y muestra la última actualización."
    if not profile:
        result.update(status="missing_series", reason="Confirma la versión de Odoo antes de elegir widgets.")
        return result
    major = profile["major"]
    release = catalog()[str(major)]
    result.update(status="guidance", series=profile["version"], kanban_template=profile["kanban_template"],
                  modifiers=profile["xml_modifiers"], owl_version=profile["owl"], source_origin=release["origin"])
    sample = "wizard" if view == "wizard" else "journal_items" if journal_items else module
    kind = "form" if view == "wizard" else view
    if kind not in release["examples"].get(sample, {}):
        sample = "sale"
    path = release["views"]["account" if sample == "journal_items" else sample]
    result["native_reference"] = _link(release, path)
    result["example"] = dict(release["examples"][sample][kind], file=path, status="source_reviewed")
    if source is not None:
        from .sources import resolve_source
        _, root, _ = resolve_source(major, source)
        if _matches(root, release, path):
            result["example"]["status"] = "local_match"
        else:
            result["example"]["status"] = "verify_local"
            result["status"] = "requires_review"
    if view in ("pivot", "graph", "search", "calendar"):
        result["widget_note"] = "Usa la arquitectura propia de la vista. Reserva los widgets de campo para el detalle compatible."
        names = []
    elif view == "wizard":
        names = ["radio", "boolean_toggle"]
    else:
        names = keys.split()
        if view == "form":
            names = (["statusbar"] if not journal_items and module in ("sale", "stock", "account", "project", "crm") else []) + [
                k for k in names if k not in ("badge", "remaining_days")]
        elif view == "list":
            names = [k for k in names if k not in ("image", "url")]
        if "timesheet" in query or "partes de horas" in query:
            names.insert(0, "float_time")
        if major == 20:
            names = ["relative_date" if k == "remaining_days" else k for k in names]
    if field_type and not widget and module == "generic" and view in ("list", "form", "kanban"):
        names = {"date": ["relative_date" if major == 20 else "remaining_days"],
                 "datetime": ["relative_date" if major == 20 else "remaining_days"],
                 "boolean": ["boolean_toggle"], "monetary": ["monetary"],
                 "many2many": ["many2many_tags"], "binary": ["image"] if view != "list" else [],
                 "selection": ["radio"] if view == "form" else ["badge"]}.get(field_type, [])
    if field_type and not widget:
        names = [k for k in names if field_type in release["widgets"][k]["types"]]
        if not names and "widget_note" not in result:
            result["widget_note"] = "Sin candidato específico para este tipo y tarea. Usa la representación nativa del campo."
    if widget:
        names = [widget]
        if widget in {"statusbar", "statinfo", "handle"}:
            preferred = "list" if widget == "handle" else "form"
            if view != preferred:
                result["widget_note"] = f"Para {widget} se recomienda {LABELS[preferred].lower()}. Comprueba el comportamiento en la vista elegida."
    result["widgets"] = [widget_info(major, k, field_type, source) for k in names]
    if any(w["status"] not in ("source_reviewed", "local_match") for w in result["widgets"]):
        result["status"] = "requires_review"
    if widget and "widget_note" in result:
        result["status"] = "requires_review"
    return result


def ux_summary(plan):
    if plan["module"] == "website":
        site = plan["website"]
        return "\n".join([f"Odoo {plan['series'] or 'por confirmar'} · {plan['menu']}", plan["layout"],
                          "Sitio web · " + site["reference"], site["layout"], site["theme"],
                          "Auditoría · " + site["audit"], "Comprueba · " + site["verify"]])
    rows = [f"Odoo {plan['series']} · {plan['menu']}", plan["entry_view"], "Datos · " + plan["layout"],
            "Filtros · " + plan["filters"],
            f"Lista <{plan['list_root']}> · Kanban {plan['kanban_template']} · {plan['owl_version']}"]
    if "widget_note" in plan:
        rows.append(plan["widget_note"])
    if "arrangement" in plan:
        rows.append(plan["arrangement"])
    for w in plan["widgets"]:
        state = {"source_reviewed": "fuente revisada", "local_match": "coincide con la fuente local",
                 "type_mismatch": "tipo incompatible", "verify_local": "verifica la fuente local",
                 "not_in_catalog": "sin verificar"}[w["status"]]
        rows.append(f"  {w['name']} · {state} · {', '.join(w.get('types', []))}")
        rows.append("    " + (w.get("purpose") or w["reason"]))
        if w.get("alternative"):
            rows.append("    Comprueba en la serie · " + w["alternative"])
    if "website" in plan:
        site = plan["website"]
        rows.extend([f"Sitio web · {site['reference']}", "  " + site["layout"], "  " + site["theme"],
                     "  Auditoría · " + site["audit"], "  Comprueba · " + site["verify"]])
    example = plan["example"]
    rows.extend([plan["feedback"], plan["performance"], plan["verify"],
                 f"Referencia de diseño · {example['xmlid']} ({example['model']}) · {plan['native_reference']}"])
    if example["status"] == "verify_local":
        rows.append("El XML local falta o difiere del revisado. Comprueba la vista instalada.")
    return "\n".join(rows)


def view_warnings(arch, model, types, major, required_readonly=()):
    """Keep an unknown provider separate from a known type conflict. Don't assume a comodel."""
    known = catalog()[str(major)]["widgets"]
    creating = any(child.tag == "form" and child.get("create", "1").lower() not in ("0", "false")
                   for child in arch)
    stack = [(node, model) for node in arch]
    while stack:
        node, owner = stack.pop()
        if node.tag == "field":
            key, name = node.get("widget"), node.get("name")
            if (creating and (owner, name) in required_readonly and not node.get("position")
                    and node.get("required", "1").lower() in ("true", "1")
                    and node.get("readonly", "1").lower() in ("true", "1")):
                yield "xml.readonly_required", (f"{owner}.{name} es obligatorio y de solo lectura sin valor inicial visible. "
                                                "Prueba crear desde el navegador. Si lo asigna create(), revisa required en la vista.")
            if key and name and not node.get("position"):
                field_type = types.get((owner, name), "")
                label = f"{owner}.{name}" if owner else name
                if key not in known:
                    alternative = replacement(key, major, field_type)
                    if alternative:
                        yield "xml.widget_series", f"{label} usa {key}. En {major}.0 comprueba {alternative} y sus opciones."
                    else:
                        yield "xml.widget_provider", f"{label} usa {key}, fuera del catálogo revisado. Comprueba proveedor, registro y assets."
                elif field_type and field_type not in known[key]["types"]:
                    expected = ", ".join(known[key]["types"])
                    yield "xml.widget_type", f"{label} es {field_type}. El widget {key} de {major}.0 declara {expected}."
            owner = ""
        if node.tag == "t" and node.get("t-name") in ("card", "kanban-box"):
            expected = "card" if major >= 18 else "kanban-box"
            if node.get("t-name") != expected and any(parent.tag == "kanban" for parent in arch):
                yield "xml.kanban_template", f"Revisa la plantilla de tarjeta de {major}.0. La referencia nativa utiliza {expected}."
        stack.extend((child, owner) for child in node)
