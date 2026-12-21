"""Human-facing terminal primitives. Never add styling to machine output."""
from contextlib import contextmanager
import os
import re
import shutil
import sys
from textwrap import fill


def clean(text):
    # Do not interpret terminal controls from project files or external documentation.
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", str(text)).expandtabs(4)


class Screen:
    def __init__(self, stream=None, *, plain=False):
        stream = stream or sys.stdout
        self.width = min(96, max(32, shutil.get_terminal_size((80, 24)).columns - 1))
        self.color = not plain and stream.isatty() and "NO_COLOR" not in os.environ and os.getenv("TERM") != "dumb"
        self.rows = []

    def ink(self, text, color="1;36"):
        return f"\033[{color}m{text}\033[0m" if self.color else text

    def line(self, text="", indent=2, color=""):
        prefix = " " * indent
        wrapped = fill(clean(text), width=self.width, initial_indent=prefix,
                       subsequent_indent=prefix, break_on_hyphens=False)
        self.rows.append(self.ink(wrapped, color) if color and wrapped else wrapped)

    def badge(self, text, tone):
        shades = {"good": "1;30;42", "warn": "1;30;43", "bad": "1;97;41", "info": "1;30;46"}
        label = clean(text)
        self.line(f"[ {label} ]", color=shades[tone])

    def heading(self, title):
        self.line()
        self.line(title, color="1;35")

    def banner(self, title):
        self.line()
        self.line("O D O O   D E V   /   " + title, color="1;35")
        self.line("─" * (self.width - 2), color="36")

    def pair(self, label, text, column=21):
        label, text = clean(label), clean(text)
        if self.width - column < 26 or len(label) > column - 4:
            self.line(label, color="1;36")
            self.line(text, indent=4)
        else:
            body = fill(text, self.width-column, break_on_hyphens=False)
            self.rows.append("  " + self.ink(label.ljust(column-2)) +
                             body.replace("\n", "\n" + " " * column))

    def __str__(self):
        return "\n".join(self.rows).rstrip() + "\n"


def welcome(version, skill_count, operations):
    """A compact dashboard. Only check the source registry, never inspect the CWD."""
    from .sources import list_sources

    ui = Screen()
    try:
        sources = list_sources()
        versions = "  ·  ".join(v.split(".")[0] for v in sources["sources"]) or "Sin registrar"
        if sources["problems"]:
            versions += "   ⚠ Revisar rutas"
    except (OSError, ValueError, RecursionError):
        versions = "Revisar registro con odoo-dev sources"
    info = f"{skill_count} guías   ·   {operations} operaciones   ·   Python {sys.version.split()[0]}"
    items = [
        ("menu", "Explorar comandos y ejemplos"),
        ("docs", "Consultar el manual sin conexión"),
        ("doctor", "Comprobar la instalación"),
        ("install", "Conectar asistentes opcionales"),
        ("init", "Configurar este proyecto"),
        ("setup", "Elegir fuentes y flujo de trabajo"),
        ("--help", "Ver todos los comandos"),
    ]
    example = 'odoo-dev plan "Reporte de ventas" -v 19'
    if ui.width < 55 or not ui.color:
        ui.banner(version)
        ui.line(info)
        ui.pair("Fuentes locales", versions)
        ui.heading("Primeros pasos")
        for command, label in items:
            ui.pair("odoo-dev " + command, label, 23)
        ui.heading("Probar sin escribir archivos")
        ui.line(example, color="1;36")
        return str(ui)

    from rich.console import Console, Group
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    console = Console(width=ui.width, highlight=False)
    commands = Table.grid(padding=(0, 2))
    commands.add_column(style="bold bright_cyan", no_wrap=True)
    for command, label in items:
        commands.add_row("odoo-dev " + command, label)
    title = Text("O D O O   D E V", "bold bright_magenta")
    title.append("   /   " + version, "dim")
    body = Group(title, Text(info, "dim"), Text.assemble(("Fuentes locales   ", "bold"), (versions, "bright_cyan")),
                 Text(), commands, Text(), Text("Probar sin escribir archivos", "bold bright_magenta"),
                 Text(example, "bold bright_cyan"))
    with console.capture() as capture:
        console.print(Panel(body, title=" Odoo 15–20 ", title_align="right", padding=(1, 2),
                            border_style="magenta", subtitle=" CLI  /  Guías  /  Proyectos ", subtitle_align="left"))
    return "\n" + capture.get()


def select_option(title, entries, prompt):
    """Use arrow keys on POSIX terminals. Keep numbered, line-based input elsewhere."""
    ui = Screen()
    ui.banner(title)
    if not ui.color or os.name != "posix" or not sys.stdin.isatty() or ui.width < 48:
        for key, label in entries:
            ui.pair(key, label, 7)
        print(ui, end="")
        return input(prompt).strip().lower()

    import select
    import termios
    import tty

    print(ui, end="")
    print("  ↑ ↓  Mover    Enter  Ver    Esc  Volver")
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    index = 0
    typed = ""
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        while True:
            rows = []
            for i, (key, label) in enumerate(entries):
                item = f" {key.upper():>2}  {label}"[:ui.width-6]
                rows.append("  " + (ui.ink("› " + item, "1;30;46") if i == index else "  " + item))
            print("\n".join(rows) + "\n  › " + typed, end="", flush=True)
            char = os.read(fd, 1)
            if char in (b"", b"\x04"):
                raise EOFError()
            if char in (b"\r", b"\n"):
                return typed or entries[index][0]
            if char == b"\x1b":
                if not select.select([fd], [], [], .10)[0]:
                    return ""
                prefix = os.read(fd, 1)
                if prefix in (b"[", b"O") and select.select([fd], [], [], .10)[0]:
                    direction = os.read(fd, 1)
                    if direction in (b"A", b"B"):
                        index = (index + (1 if direction == b"B" else -1)) % len(entries)
                        typed = ""
            elif char in (b"\x7f", b"\x08"):
                typed = typed[:-1]
            elif char.isalnum() or char == b"-":
                typed = (typed + char.decode("ascii").lower())[:25]
                index = next((i for i, (k, _) in enumerate(entries) if k == typed), index)
            print(f"\r\033[{len(entries)}A\033[J", end="")
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, saved)
        print()


@contextmanager
def progress(label, *, enabled):
    """Delay the activity indicator. Never emit escapes on a pipe or during prompts."""
    if not enabled or not Screen(sys.stderr).color:
        yield
        return
    from threading import Event, Thread
    from rich.console import Console
    done = Event()

    def display():
        if not done.wait(.5):
            terminal = Console(stderr=True, markup=False, highlight=False)
            with terminal.status(label, spinner="dots", spinner_style="bright_cyan"):
                done.wait()

    worker = Thread(target=display, daemon=True)
    worker.start()
    try:
        yield
    finally:
        done.set()
        worker.join()


def ask(text):
    try:
        return input(text).strip()
    except (EOFError, KeyboardInterrupt) as exc:
        raise ValueError("Operación cancelada antes de instalar.") from exc
