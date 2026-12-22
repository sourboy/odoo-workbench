"""Textual terminal client. Keep the engine usable without a display."""
from pathlib import Path
from threading import Thread
import webbrowser

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Footer, Input, LoadingIndicator, OptionList, Static

from ..console import clean
from ..manual import chapters
from ..panel import make_panel_server, panel_url
from ..sources import series
from ..workbench_state import Store, allowed
from ..operations import engine
from ..operations.context import destination, project_at
from .desk_actions import perform
from .project_picker import configured_projects
from .workbench import LEVELS, SHORTCUTS, options


AREAS = {
    "1": ("Estado y proyectos", ("1", "9", "10", "15", "17")),
    "2": ("Desarrollo y diseño", ("2", "3", "13", "14")),
    "3": ("Diagnóstico y seguridad", ("4", "5", "18")),
    "4": ("Pruebas y entrega", ("6", "24", "7", "25", "23")),
    "5": ("Asistente y conocimiento", ("8", "12", "16", "19")),
    "6": ("Preferencias y mantenimiento", ("11", "20", "21", "22")),
}


class Desk(App):
    TITLE = "Odoo Workbench"
    CSS = """
    Screen { background: $background; }
    #brand { height: 3; padding: 0 2; background: $surface; color: $accent; text-style: bold; }
    #context { height: 1; margin: 0 2; color: $text-muted; }
    #body { height: 1fr; }
    #choices { width: 39; border: round $primary; padding: 0 1; }
    #choices:focus { border: round $accent; }
    #page { width: 1fr; border: round $primary-muted; padding: 0 2; }
    #heading { height: auto; text-style: bold; color: $accent; margin-bottom: 1; }
    #output { height: auto; }
    #busy { height: 1; display: none; }
    #entry { margin: 0 1; }
    .narrow #body { layout: vertical; }
    .narrow #choices { height: 2fr; width: 1fr; }
    .narrow #page { height: 3fr; width: 1fr; padding: 0 1; }
    .narrow #brand { height: 1; }
    """
    BINDINGS = [("escape", "back", "Volver"), ("/", "focus_search", "Buscar"),
                ("ctrl+p", "projects", "Proyectos"), ("ctrl+g", "areas", "Áreas"),
                ("ctrl+t", "colors", "Tema"), ("ctrl+q", "quit", "Salir")]
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, store=None, cwd=None):
        super().__init__()
        self.store = store or Store()
        self.cwd = cwd or Path.cwd()
        self.level = self.store.get("level")
        self.project = None
        self.server = None
        self.question = ""
        self.running_task = False
        self.mode = ""
        self.pending = ""
        self.fields = {}
        self.items = {}
        self.visible_keys = []

    def compose(self) -> ComposeResult:
        yield Static("", id="brand")
        yield Static("", id="context", markup=False)
        with Horizontal(id="body"):
            yield OptionList(id="choices")
            with VerticalScroll(id="page"):
                yield Static("", id="heading", markup=False)
                yield Static("", id="output", markup=False)
        yield LoadingIndicator(id="busy")
        yield Input(placeholder="Número, búsqueda o pregunta + Enter", id="entry", select_on_focus=False, max_length=500)
        yield Footer()

    def on_resize(self, event):
        compact = event.size.width < 82
        self.screen.set_class(compact, "narrow")
        if self.query("#brand"):
            logo = Text("odoo   /   W O R K B E N C H", style="bold #ae97ff") if compact else Text.assemble(
                ("  ▄██▄   ▄████  ▄██▄   ▄██▄\n", "bold #d793f7"),
                (" █▀  ▀█ █▀  ██ █▀  ▀█ █▀  ▀█", "bold #a9a4ff"),
                ("    W O R K B E N C H\n", "bold"),
                (" ▀█▄▄█▀ ▀█▄▄██ ▀█▄▄█▀ ▀█▄▄█▀", "bold #52cddd"),
                ("    Centro de trabajo Odoo", "dim"))
            self.query_one("#brand", Static).update(logo)

    def on_mount(self):
        theme = self.store.get("theme", "textual-dark")
        if theme in self.available_themes:
            self.theme = theme
        self.menu = self.query_one("#choices", OptionList)
        self.entry = self.query_one("#entry", Input)
        try:
            detected = project_at(self.cwd)
            if not detected[2] and str(detected[0]) == self.store.get("root"):
                detected = detected._replace(version=self.store.get("series"))
            if detected[2]:
                self.project = detected
        except (OSError, ValueError):
            pass
        self.home()

    def tell(self, heading, body):
        self.query_one("#heading", Static).update(clean(heading))
        self.query_one("#output", Static).update(clean(body))
        self.query_one("#page", VerticalScroll).scroll_home(animate=False)

    def choices(self, mode, items, title, body):
        self.mode = mode
        self.items = dict(items)
        self.entry.value = ""
        self.entry.placeholder = "Número o búsqueda + Enter · Esc para volver"
        self.display_choices("")
        self.entry.focus()
        self.tell(title, body)

    def display_choices(self, query):
        self.visible_keys = [k for k, label in self.items.items() if not query or
                             (k.startswith(query) if query.isdecimal() else query.casefold() in label.casefold())]
        self.menu.clear_options()
        self.menu.add_options([Text(f"{k:>2}  {clean(self.items[k])}") for k in self.visible_keys])
        if self.visible_keys:
            self.menu.highlighted = 0

    def home(self):
        self.pending = ""
        self.fields = {}
        if self.level not in LEVELS:
            self.levels()
            return
        entries = dict(options(self.level))
        keys = {k: entries[k] for k in "12345678"}
        keys.update({n: entries[k] for n, k in SHORTCUTS.items() if k in entries})
        if self.level != "1" and not allowed("create"):
            keys.pop("2")
        keys["3"] = "Diseño y revisión web"
        if self.level != "1":
            keys["4"] = "Revisar código"
        if "13" in keys:
            keys["13"] = "Comparar versiones"
        keys.update({"15": "Historial", "16": "Asistente local"})
        if self.level != "1":
            keys["17"] = "Monitor del entorno"
            keys["18"] = "Revisión incremental"
            keys.update({"19": "Conocimiento local", "20": "Actualizaciones", "21": "Extensiones"})
        keys["22"] = "Cambiar tema"
        if self.level != "1":
            keys["23"] = "Elegir fuentes de Odoo"
            if allowed("create"):
                keys["24"] = "Probar módulo en Odoo (Docker)"
                keys["25"] = "Exportar paquete de producción"
        keys["0"] = "Salir"
        context = "Sin proyecto · 10 para elegir"
        if self.project:
            root, _, version = self.project
            context = f"Odoo {version} · {root}"
            self.store.put("root", str(root))
            self.store.put("series", version)
        access = "lectura" if not allowed("create") else "mantenimiento" if allowed("update") else "desarrollo"
        self.query_one("#context", Static).update(clean(f"{LEVELS[self.level]} · {access} · {context}"))
        tip = {"1": "Empieza con 1 para conocer el estado. El 7 explica qué falta para entregar.",
               "2": "Crea un módulo con 2 y revisa el código con 4. Confirma la carpeta antes de crear.",
               "3": "Compara dos versiones con 13. Usa 18 para revisar solo los módulos afectados.",
               "4": "Explora dependencias con 14, impacto con 13 y riesgo de entrega con 7."}
        if "2" not in keys:
            tip["2"] = "Revisa código con 4 y comprueba las pruebas con 6. Tu acceso es de lectura."
        self.choices("home", keys, "¿Qué quieres hacer hoy?", tip[self.level] +
                     "\n\nCtrl+G agrupa las acciones por área. Usa números y Enter, flechas o ratón. Escribe una pregunta para consultar al asistente local."
                     "\n\nEl historial guarda acciones y resultados breves en este equipo.")
        self.entry.placeholder = "Número, búsqueda o pregunta + Enter"

    def levels(self):
        self.choices("levels", [*LEVELS.items(), ("0", "Volver" if self.level else "Salir")],
                     "Elige tu experiencia", "Puedes cambiarla con 11. El perfil adapta la ayuda. Los permisos se administran por separado.")

    def action_projects(self):
        if self.running_task or not self.level:
            return
        paths = [self.cwd, *(Path(r["root"]) for r in configured_projects())]
        recent = self.store.get("root")
        if recent and Path(recent).is_dir():
            paths.append(Path(recent))
        if self.project:
            paths.append(self.project[0])
        self.paths = {str(i): p for i, p in enumerate(dict.fromkeys(paths), 1)}
        self.other = str(len(self.paths) + 1)
        self.choices("projects", [(k, str(p)) for k, p in self.paths.items()] +
                     [(self.other, "Otra carpeta"), ("0", "Volver")], "Selecciona proyecto", "Se recuerda solo en este equipo.")

    def action_areas(self):
        if self.running_task or not self.level:
            return
        self.home()
        self.all_actions = self.items
        groups = [(k, label) for k, (label, keys) in AREAS.items() if any(i in self.items for i in keys)]
        self.choices("areas", groups + [("0", "Volver")], "Elige un área",
                     "Las acciones conservan su número habitual. Esc muestra todas las opciones.")

    def action_focus_search(self):
        if self.running_task or not hasattr(self, "entry"):
            return
        self.entry.value = ""
        self.entry.placeholder = "Escribe para filtrar acciones o buscar…"
        self.entry.focus()

    def action_colors(self):
        if not self.running_task:
            names = ["textual-dark", "textual-light", "nord", "dracula"]
            self.theme = names[(names.index(self.theme) + 1) % len(names)]
            self.store.put("theme", self.theme)

    def action_back(self):
        if self.running_task:
            return
        if self.mode == "levels" and not self.level:
            self.exit()
        else:
            self.home()

    def prompt(self, field, title, hint):
        self.mode = "input"
        self.field = field
        self.menu.clear_options()
        self.menu.add_option(Text("Esc   Volver"))
        self.visible_keys = []
        self.tell(title, hint + "\n\nEsc cancela y vuelve al menú.")
        self.entry.value = ""
        self.entry.placeholder = title
        self.entry.focus()

    def on_key(self, event):
        if event.key in ("pageup", "pagedown") and not self.running_task:
            page = self.query_one("#page", VerticalScroll)
            (page.scroll_page_up if event.key == "pageup" else page.scroll_page_down)()
            event.stop()
            return
        if not hasattr(self, "entry") or self.running_task:
            return
        if self.entry.has_focus and event.key in ("up", "down") and self.visible_keys:
            self.menu.focus()
            step = 1 if event.key == "down" else -1
            self.menu.highlighted = ((self.menu.highlighted or 0) + step) % len(self.visible_keys)
            event.stop()
        elif not self.entry.has_focus and event.is_printable and event.character:
            self.entry.focus()
            self.entry.value += event.character
            self.entry.cursor_position = len(self.entry.value)
            event.stop()

    @on(Input.Changed)
    def filter_choices(self, event):
        if self.mode not in ("input", "confirm", "updates", "confirm_test", "confirm_export") and event.value == self.entry.value:
            self.display_choices(event.value.strip())

    @on(OptionList.OptionSelected)
    def clicked(self, event):
        if self.mode == "input":
            self.action_back()
        elif event.option_index < len(self.visible_keys):
            self.pick(self.visible_keys[event.option_index])

    @on(Input.Submitted)
    def submitted(self, event):
        text = event.value.strip()
        if self.running_task:
            return
        if self.mode == "input":
            self.answer(text)
        elif self.mode in ("confirm", "updates", "confirm_test", "confirm_export"):
            if text in ("", "0", "1"):
                self.pick(text or "0")
            else:
                self.entry.value = ""
                self.entry.placeholder = "Solo 1 confirma. Enter vacío cancela."
        elif text in self.items:
            self.pick(text)
        elif text.isdecimal():
            self.entry.value = ""
            self.tell("Opción no disponible", "Elige un número del menú. Esc restaura la lista.")
        elif self.visible_keys:
            self.pick(self.visible_keys[0])
        elif self.mode == "home" and text:
            self.pick("16", text)

    def set_project(self, project):
        self.stop_panel()
        self.question = ""
        self.project = project
        pending, value = self.pending, self.fields.get("query", "")
        self.home()
        if pending:
            self.pick(pending, value)

    def answer(self, value):
        try:
            if self.field == "path":
                if not value:
                    return self.home()
                detected = project_at(value)
                if not detected[2]:
                    self.candidate = detected
                    return self.prompt("version", "Versión de Odoo", "Por ejemplo 19")
                self.set_project(detected)
            elif self.field == "version":
                self.set_project(self.candidate._replace(version=series(value)))
            elif self.field == "source":
                from ..sources import source_root
                if not value:
                    return self.home()
                version, path, _ = source_root(value, self.project[2])
                self.store.put("source:" + version, str(path))
                self.home()
                self.tell("Fuentes comprobadas", f"Odoo {version} · {path}\nRepite la revisión con 7.")
            elif self.field == "export_resources":
                parts = value.split()
                if parts:
                    self.fields["export_cpus"] = float(parts[0])
                    if len(parts) >= 2:
                        self.fields["export_ram"] = float(parts[1])
                    if len(parts) >= 3:
                        self.fields["export_pg_ram"] = float(parts[2])
                self._confirm_export(self.fields.get("export_profile", "docker"))
            elif self.field == "create":
                dest = destination(self.project[1], value)
                self.fields["create"] = value
                preview = engine.execute("scaffold", dest, self.project.version, dry_run=True)
                self.fields["destination"] = dest
                self.choices("confirm", {"0": "Cancelar", "1": "Crear módulo"}, "Confirmar creación",
                             f"Odoo {self.project[2]} · {dest}\n" + "\n".join(preview["files"]))
                self.entry.placeholder = "1 confirma · 0 o Enter vacío cancela"
            elif self.field == "7" or value:
                self.launch(self.field, value)
        except (OSError, ValueError) as exc:
            self.tell("Revisa el dato", str(exc))

    def pick(self, key, query=""):
        if self.running_task or key not in self.items:
            return
        if key == "0":
            if self.mode == "home":
                self.exit()
            else:
                self.action_back()
            return
        if self.mode == "levels":
            self.level = key
            self.store.put("level", key)
            self.home()
        elif self.mode == "areas":
            label, keys = AREAS[key]
            items = [(k, self.all_actions[k]) for k in keys if k in self.all_actions]
            self.choices("area", items + [("0", "Volver")], label, "Selecciona una opción o vuelve con Esc.")
        elif self.mode == "area":
            self.home()
            self.pick(key)
        elif self.mode == "projects":
            self.field = "path"
            if key == self.other:
                self.prompt("path", "Ruta del proyecto", "Indica la carpeta de tu proyecto Odoo.")
            else:
                self.answer(str(self.paths[key]))
        elif self.mode == "confirm":
            try:
                current = project_at(self.project[0])
                if current[1] != self.project[1] or current[2] not in ("", self.project[2]) or (
                    destination(current[1], self.fields["create"]) != self.fields["destination"]
                ):
                    raise ValueError("El proyecto cambió. Selecciona de nuevo con 10.")
            except (ValueError, OSError) as exc:
                self.home()
                self.tell("Creación cancelada", str(exc))
                return
            self.launch("2", self.fields["create"], True)
        elif self.mode == "updates":
            self.launch("20", self.fields["preview"], confirmed=True)
        elif self.mode == "confirm_test":
            self.launch("24", self.fields["test_addon"], confirmed=True)
        elif self.mode == "confirm_export":
            payload = "|".join([
                self.fields.get("export_profile", "docker"),
                str(self.fields.get("export_cpus") or ""),
                str(self.fields.get("export_ram") or ""),
                str(self.fields.get("export_pg_ram") or ""),
            ])
            self.launch("25", payload, confirmed=True)
        elif self.mode == "export_profile":
            profile_name = {"1": "docker", "2": "cloud", "3": "bigdata"}[key]
            self.fields["export_profile"] = profile_name
            self.fields["export_cpus"] = None
            self.fields["export_ram"] = None
            self.fields["export_pg_ram"] = None
            default_hint = {"docker": "4 8", "cloud": "4 8 8", "bigdata": "8 16 16"}[profile_name]
            self.prompt(
                "export_resources",
                f"Recursos para {profile_name} (vCPU RAM_GiB [PG_RAM_GiB])",
                f"Ejemplo · {default_hint} · Pulsa Enter para usar los valores guardados o recomendados.",
            )
        elif self.mode == "test_pick":
            addon_name = self.test_addons[key]
            self._confirm_lab_test(addon_name)
        elif self.mode == "web":
            if key == "1":
                self.prompt("3", "Objetivo del sitio", "Ejemplo · captar clientes para ventas")
            else:
                self.launch("webcheck")
        elif self.mode == "manual":
            section = self.sections[key]
            self.tell(section["title"], section["body"])
        elif self.mode == "extensions":
            self.launch("ext:" + self.extensions[key])
        elif key == "10":
            self.action_projects()
        elif key == "11":
            self.levels()
        elif key == "12":
            self.sections = {str(i["number"]): i for i in chapters()}
            self.choices("manual", [(k, i["title"]) for k, i in self.sections.items()] + [("0", "Volver")],
                         "Manual local", "Elige un capítulo. Esc vuelve al inicio.")
        elif key == "22":
            self.action_colors()
            self.home()
        elif not self.project and key != "20":
            self.pending = key
            self.fields["query"] = query
            self.action_projects()
        elif key == "24":
            scan = engine.read("inspect", self.project[1])
            names = [a["name"] for a in scan.get("addons", [])]
            if not names:
                self.tell("Sin módulos", "No se encontraron addons en esta carpeta.")
            elif len(names) == 1:
                self._confirm_lab_test(names[0])
            else:
                self.test_addons = {str(i): name for i, name in enumerate(names, 1)}
                self.choices("test_pick", [(k, n) for k, n in self.test_addons.items()] + [("0", "Volver")],
                             "Probar módulo en Odoo (Docker)", "Elige el módulo para instalar y probar en contenedores desechables.")
        elif key == "25":
            self.choices(
                "export_profile",
                {
                    "1": "Docker todo-en-uno (Odoo + PostgreSQL privado)",
                    "2": "Cloud (PostgreSQL gestionado/separado con TLS)",
                    "3": "Big Data (alto volumen PostgreSQL, sin ClickHouse obligatorio)",
                    "0": "Volver",
                },
                "Exportar paquete de producción",
                "Elige la topología destino. Se calculará odoo.conf + PostgreSQL y se ejecutará la puerta de seguridad antes de empaquetar.",
            )
        elif key == "23":
            self.prompt("source", "Carpeta del código fuente de Odoo", "Selecciona la raíz que contiene odoo/release.py. Se recordará para esta serie.")
        elif key == "21":
            items = self.store.get("extensions", {})
            self.extensions = {str(i): name for i, name in enumerate(items, 1)}
            self.choices("extensions", [(k, items[n]["label"]) for k,n in self.extensions.items()] + [("0", "Volver")],
                         "Extensiones locales", "Activa recetas con 20. Solo consultas, planes y diseño web.")
        elif key == "3":
            self.choices("web", {"1": "Diseñar", "2": "Revisar archivos", "0": "Volver"},
                         "Sitio web", "Diseña una página o revisa archivos de tu proyecto.")
        elif key == "2" and self.level != "1":
            self.prompt("create", "Nombre del módulo", "Ejemplo · entregas_demo")
        elif key in ("2", "8", "16", "19") and not query:
            self.prompt(key, "¿Qué necesitas?", "Ejemplo · quiero mejorar las ventas")
        elif key == "13" or (key == "7" and self.level in ("3","4")):
            self.prompt(key, "Carpeta de la versión anterior", "Enter omite la comparación." if key == "7" else "Elige una copia distinta.")
        else:
            self.launch(key, query)

    def _confirm_export(self, profile_name):
        try:
            preview = engine.execute(
                "release-export",
                self.project[0],
                self.project[2],
                profile=profile_name,
                cpus=self.fields.get("export_cpus"),
                ram_gb=self.fields.get("export_ram"),
                pg_ram_gb=self.fields.get("export_pg_ram"),
                dry_run=True,
            )
        except (OSError, ValueError) as exc:
            self.home()
            self.tell("Exportación bloqueada", str(exc))
            return
        self.fields["export_profile"] = profile_name
        o = preview["sizing"]["odoo"]
        p = preview["sizing"]["postgresql"]
        body = (
            f"Proyecto · {preview['project']} · Odoo {preview['series']} · Perfil {profile_name} (Dockerfile Multi-stage)\n"
            f"Dimensionamiento · workers={o['workers']}, cron={o['max_cron_threads']}, db_maxconn={o['db_maxconn']} · "
            f"PG shared_buffers={p['shared_buffers']}, max_conn={p['max_connections']}\n"
            f"Puerta seguridad · OK ({preview['security_gate']['addons_checked']} módulos, {preview['security_gate']['warnings']} avisos)\n"
            f"Comprimido · {preview['archive']}\n"
            f"Plantilla .env · {preview['env_file']} (redeployable con ./deploy.sh redeploy)"
        )
        self.choices("confirm_export", {"0": "Cancelar", "1": "Exportar paquete (.tar.gz + .env)"},
                     "Confirmar exportación de producción", body)
        self.entry.placeholder = "1 confirma · 0 o Enter vacío cancela"

    def _confirm_lab_test(self, addon_name):
        preview = engine.execute("test-run", self.project[1] / addon_name, self.project[2], run=False)
        self.fields["test_addon"] = addon_name
        body = (
            f"Módulo · {preview['addon']} · Odoo {preview['series']}\n"
            f"Imágenes locales · {', '.join(preview['images'])}\n"
            f"Etapas · {' → '.join(preview['stages'])} (red interna, sin tocar bases existentes)\n"
            "Solo ejecutar código de confianza."
        )
        self.choices("confirm_test", {"0": "Cancelar", "1": "Ejecutar pruebas en Docker"}, "Confirmar laboratorio Docker", body)
        self.entry.placeholder = "1 confirma · 0 o Enter vacío cancela"

    def launch(self, key, value="", confirmed=False):
        if key == "16":
            if self.question and value.casefold().startswith(("y ", "¿y ", "también ")):
                value = self.question[-500:] + " · " + value
            self.question = value
        self.running_task = True
        self.menu.disabled = self.entry.disabled = True
        self.query_one("#busy").display = True
        self.tell("Trabajando…", "Consultando datos locales.")
        self.execute_task(key, value, confirmed)

    @work(thread=True, exclusive=True)
    def execute_task(self, key, value, confirmed):
        outcome = "Consulta"
        metrics = {}
        try:
            if key == "9":
                text = self.open_panel()
            else:
                text = perform(key, self.project or (self.cwd, self.cwd, ""), self.store, self.level, value, confirmed=confirmed, metrics=metrics)
            if key in ("1","4","5","6","7","13","18","24","25"):
                outcome = " · ".join(f"{k}: {v}" for k, v in metrics.items() if k not in ("scope", "baseline", "revision")) or "Sin autorización de entrega"
        except Exception as exc:
            text = str(exc) if isinstance(exc, (ValueError, OSError)) else f"No se completó la acción ({type(exc).__name__})."
            outcome = "Revisar"
        self.call_from_thread(self.finished_task, key, text, confirmed, outcome, metrics)

    def finished_task(self, key, text, confirmed, outcome, metrics):
        self.running_task = False
        self.menu.disabled = self.entry.disabled = False
        self.query_one("#busy").display = False
        self.home()
        label = self.items.get(key, "Revisión web" if key == "webcheck" else "Extensión")
        if self.project and key != "15":
            self.store.record(self.project[0], self.project[2], label, outcome,
                              scope=metrics.get("scope", ""), baseline=metrics.get("baseline", ""),
                              revision=metrics.get("revision", ""))
        if key == "20" and not confirmed and allowed("update") and outcome != "Revisar":
            self.fields["preview"] = metrics["preview"]
            self.choices("updates", {"0": "Volver", "1": "Sincronizar copias gestionadas"}, label, text)
            self.entry.placeholder = "1 confirma · 0 o Enter vacío cancela"
        else:
            if key == "16":
                text += "\n\nPara continuar, empieza con «y …». Cambiar de proyecto borra el contexto."
            self.tell(label if outcome != "Revisar" else "Revisa la operación", text)

    def open_panel(self):
        if not self.server:
            self.server = make_panel_server(self.project.panel_target, self.project.version, port=0)
            Thread(target=self.server.serve_forever, daemon=True).start()
        url = panel_url("127.0.0.1", self.server.server_address[1])
        if self.level == "1":
            url += "/#resumen"
        webbrowser.open(url)
        return "Panel local en modo lectura · " + url + "\nSe cierra al cambiar de proyecto o salir."

    def stop_panel(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def on_unmount(self):
        self.stop_panel()
