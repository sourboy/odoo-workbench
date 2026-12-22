"""Human-facing terminal primitives backed by Rich. Never add styling to machine output."""
from contextlib import contextmanager
import os
import re
import shutil
import sys
from textwrap import fill

from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .brand import BANNER_TITLE


_STYLE_MAP = {
    "1;36": "bold bright_cyan",
    "36": "cyan",
    "1;35": "bold bright_magenta",
    "1;31": "bold bright_red",
    "1;33": "bold bright_yellow",
    "1;30;42": "bold black on green",
    "1;30;43": "bold black on yellow",
    "1;97;41": "bold bright_white on red",
    "1;30;46": "bold black on cyan",
}


def clean(text):
    # Do not interpret terminal controls from project files or external documentation.
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", str(text)).expandtabs(4)


def make_console(*, stream=None, plain=False, width=None):
    """Build a Rich Console that never emits ANSI escapes when plain, piped or NO_COLOR."""
    stream = stream or sys.stdout
    cols = width or min(96, max(32, shutil.get_terminal_size((80, 24)).columns - 1))
    use_color = (
        not plain
        and stream.isatty()
        and "NO_COLOR" not in os.environ
        and os.getenv("TERM") != "dumb"
    )
    return Console(
        file=stream,
        width=cols,
        force_terminal=use_color,
        no_color=not use_color,
        color_system="standard" if use_color else None,
        markup=False,
        highlight=False,
        soft_wrap=True,
    )


class Screen:
    """Rich-backed structured terminal buffer with strict width and NO_COLOR guarantees."""

    def __init__(self, stream=None, *, plain=False):
        stream = stream or sys.stdout
        self.width = min(96, max(32, shutil.get_terminal_size((80, 24)).columns - 1))
        self.color = (
            not plain
            and stream.isatty()
            and "NO_COLOR" not in os.environ
            and os.getenv("TERM") != "dumb"
        )
        self._console = Console(
            width=self.width,
            force_terminal=self.color,
            no_color=not self.color,
            color_system="standard" if self.color else None,
            markup=False,
            highlight=False,
            soft_wrap=True,
        )
        self.rows = []

    def _style(self, color):
        return _STYLE_MAP.get(color, color)

    def ink(self, text, color="1;36"):
        if not self.color or not color:
            return text
        with self._console.capture() as capture:
            self._console.print(Text(text, style=self._style(color)), end="")
        return capture.get()

    def line(self, text="", indent=2, color=""):
        prefix = " " * indent
        wrapped = fill(
            clean(text),
            width=self.width,
            initial_indent=prefix,
            subsequent_indent=prefix,
            break_on_hyphens=False,
        )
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
        self.line(BANNER_TITLE + "   /   " + title, color="1;35")
        self.line("─" * (self.width - 2), color="36")

    def pair(self, label, text, column=21):
        label, text = clean(label), clean(text)
        if self.width - column < 26 or len(label) > column - 4:
            self.line(label, color="1;36")
            self.line(text, indent=4)
        else:
            body = fill(text, self.width - column, break_on_hyphens=False)
            self.rows.append(
                "  "
                + self.ink(label.ljust(column - 2))
                + body.replace("\n", "\n" + " " * column)
            )

    def renderable(self, obj):
        """Append any Rich renderable (Table, Panel, etc.) respecting width and color."""
        with self._console.capture() as capture:
            self._console.print(obj)
        text = capture.get().rstrip("\n")
        if text:
            self.rows.append(text)

    def __str__(self):
        return "\n".join(self.rows).rstrip() + "\n"


def wordmark():
    ui = Screen()
    if ui.width < 55 or not ui.color:
        return "Odoo Workbench"
    return "\n".join(ui.ink(line, tone) for line, tone in zip((
        "   ▄███▄                 ██",
        "   █◕█◕█       ▄██▄   ▄████  ▄██▄   ▄██▄",
        "  ▄█████▄     █▀  ▀█ █▀  ██ █▀  ▀█ █▀  ▀█   W O R K B E N C H",
        " ▄▀  █  ▀▄    ▀█▄▄█▀ ▀█▄▄██ ▀█▄▄█▀ ▀█▄▄█▀",
    ), ("bright_magenta", "bright_magenta", "bright_blue", "bright_cyan")))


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
        ("menu", "Abrir el menú guiado por nivel"),
        ("workspace", "Crear o abrir un proyecto Odoo"),
        ("new", "Crear un módulo nuevo (alias de scaffold)"),
        ("plan", "Planificar antes de programar"),
        ("review", "Revisar un módulo antes de subir"),
        ("docs", "Consultar el manual sin conexión"),
        ("doctor", "Comprobar la instalación"),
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

    console = Console(width=ui.width, highlight=False)
    commands = Table.grid(padding=(0, 2))
    commands.add_column(style="bold bright_cyan", no_wrap=True)
    for command, label in items:
        commands.add_row("odoo-dev " + command, label)
    title = Text(BANNER_TITLE, "bold bright_magenta")
    title.append("   /   " + version, "dim")
    body = Group(
        Text.from_ansi(wordmark()), title,
        Text(info, "dim"),
        Text.assemble(("Fuentes locales   ", "bold"), (versions, "bright_cyan")),
        Text(),
        commands,
        Text(),
        Text("Probar sin escribir archivos", "bold bright_magenta"),
        Text(example, "bold bright_cyan"),
    )
    with console.capture() as capture:
        console.print(
            Panel(
                body,
                title=" Odoo 15–20 ",
                title_align="right",
                padding=(1, 2),
                border_style="magenta",
                subtitle=" CLI  /  Panel  /  Skills  /  MCP ",
                subtitle_align="left",
            )
        )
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
    print("  Número o ↑ ↓  ·  Enter elegir  ·  Esc volver")
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    index = 0
    typed = ""
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        while True:
            rows = []
            for i, (key, label) in enumerate(entries):
                item = f" {key.upper():>2}  {label}"[: ui.width - 6]
                rows.append("  " + (ui.ink("› " + item, "1;30;46") if i == index else "  " + item))
            print("\n".join(rows) + "\n  › " + typed, end="", flush=True)
            char = os.read(fd, 1)
            if char in (b"", b"\x04"):
                raise EOFError()
            if char in (b"\r", b"\n"):
                return typed or entries[index][0]
            if char == b"\x1b":
                if not select.select([fd], [], [], 0.10)[0]:
                    return ""
                prefix = os.read(fd, 1)
                if prefix in (b"[", b"O") and select.select([fd], [], [], 0.10)[0]:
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

    done = Event()

    def display():
        if not done.wait(0.5):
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
