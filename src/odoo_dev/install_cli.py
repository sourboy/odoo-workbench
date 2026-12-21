"""Interactive selection is kept separate from the filesystem operations."""
import sys

from .console import Screen, ask
from .skill_install import AGENTS, detect_clients, destinations, install_skill, sync_skills


def configure(install, update):
    for command in (install, update):
        command.add_argument("--agent", action="append", choices=tuple(AGENTS),
                              help="Elige un cliente. Se puede repetir.")
        command.add_argument("--local", action="store_true", help="Limitar a esta carpeta de proyecto.")
    install.add_argument("--skills", action="store_true", help="Instalar únicamente la guía de entrada.")
    install.add_argument("--detected", action="store_true", help="Elegir los clientes detectados.")
    install.add_argument("--yes", action="store_true", help="Confirmar la selección de --detected.")
    install.add_argument("--update", action="store_true", help="Actualizar copias gestionadas sin ediciones propias.")
    update.add_argument("--apply", action="store_true", help="Aplicar las actualizaciones de las copias gestionadas.")


def install_guides(args):
    if args.agent and args.detected:
        raise ValueError("Elige --agent o --detected.")
    if args.agent:
        selected = destinations(args.agent, args.local)
        if len(selected) == 1:
            return install_skill(selected[0], local=args.local, update=args.update, dry_run=args.dry_run)
        return sync_skills(selected, local=args.local, apply=not args.dry_run, update=args.update)
    detected = detect_clients()
    if args.detected:
        result = sync_skills(detected, local=args.local, apply=args.yes and not args.dry_run,
                             update=args.update) if detected else {"ok": True, "status": "empty", "results": []}
        return {**result, "detected": detected}
    overview = {"ok": True, "status": "cli_ready", "detected": detected, "available": list(AGENTS),
                "next": "odoo-dev install --detected --dry-run"}
    if args.no_input or not sys.stdin.isatty():
        return overview

    ui = Screen()
    ui.banner("Instalación")
    ui.badge("CLI LISTA", "good")
    ui.line("Puedes trabajar desde la terminal. Las guías para asistentes son opcionales.")
    ui.heading("Elige asistentes")
    names = list(AGENTS)
    for pos, name in enumerate(names, 1):
        label = "Carpeta compartida" if name == "agents" else name
        ui.pair(str(pos), label + ("   ·   Detectado" if name in detected else ""), 7)
    ui.line("Escribe números separados por comas, D para detectados o Enter para usar solo la CLI.")
    print(ui, end="")
    value = ask("  Selección › ").lower()
    if not value:
        return overview
    if value == "d":
        selected = detected
    else:
        choices = {str(i): name for i, name in enumerate(names, 1)}
        try:
            selected = [choices[item.strip()] for item in value.split(",")]
        except KeyError as exc:
            raise ValueError("Selección desconocida. Vuelve a ejecutar odoo-dev install.") from exc
    if not selected:
        return overview
    preview = sync_skills(selected, local=args.local, update=args.update)
    if not preview["ok"]:
        return preview
    for row in preview["results"]:
        print("  · " + row["path"])
    if ask("¿Instalar las guías indicadas? [s/N] ").lower() in ("s", "si", "sí"):
        return sync_skills(selected, local=args.local, apply=True, update=args.update)
    return preview
