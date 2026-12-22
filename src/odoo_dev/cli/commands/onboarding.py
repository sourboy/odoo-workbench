"""Onboarding, installation, help, sources and workflow Typer commands."""
from enum import Enum
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Optional

import sys
import typer

from ...agent_output import serialize
from ...cli_help import UsageError, children, help_page, menu
from ...install_cli import install_guides
from ...skill_install import AGENTS
from ..dispatch import execute
from ..runtime import OdooTyper, get_state, run_action


AgentChoice = Enum("AgentChoice", {k: k for k in AGENTS}, type=str)


def register(app: OdooTyper) -> None:
    @app.command("tui", help="Abrir la interfaz de terminal con ratón, teclado y preferencias locales.")
    def cmd_tui(ctx: typer.Context) -> None:
        state = get_state(ctx)
        state.finalize()
        if state.no_input or not (sys.stdin.isatty() and sys.stdout.isatty()):
            print(serialize({"interactive": False}, state.format or "json") if state.json else
                  "Abre odoo-workbench tui en una terminal interactiva.")
            return
        from ..desk import Desk
        Desk().run()

    @app.command("menu", help="Abrir el menú de trabajo por nivel o consultar la ayuda.")
    def cmd_menu(ctx: typer.Context) -> None:
        state = get_state(ctx)
        state.finalize()
        root_cmd = ctx.find_root().command
        if not state.json:
            if not state.no_input and not state.dry_run and sys.stdin.isatty() and sys.stdout.isatty():
                from ..workbench import start
                start(root_cmd)
            else:
                menu(root_cmd, interactive=False)
            return
        text = help_page(root_cmd, plain=True, prog="odoo-dev")
        print(serialize({"help": text}, state.format or "json"))

    @app.command("help", help="Ver opciones y ejemplos de un comando.")
    def cmd_help(
        ctx: typer.Context,
        topic: Annotated[Optional[list[str]], typer.Argument(help="Comando y, si corresponde, acción.")] = None,
    ) -> None:
        state = get_state(ctx)
        state.finalize()
        page = ctx.find_root().command
        prog = "odoo-dev"
        for name in topic or []:
            subs = children(page)
            aliases = getattr(page, "_aliases", {})
            resolved = aliases.get(name, name)
            if resolved not in subs:
                raise UsageError("Comando de ayuda desconocido.")
            page = subs[resolved]
            prog = f"{prog} {resolved}"
        text = help_page(page, plain=state.json, prog=prog)
        print(serialize({"help": text}, state.format or "json") if state.json else text.rstrip())

    @app.command("docs", help="Leer el manual sin conexión.")
    def cmd_docs(
        ctx: typer.Context,
        topic: Annotated[Optional[list[str]], typer.Argument(help="Capítulo, número, palabra clave o todo.")] = None,
    ) -> None:
        run_action(ctx, "docs", SimpleNamespace(topic=list(topic or [])), execute)

    @app.command("doctor", help="Comprobar la instalación y los adaptadores.")
    def cmd_doctor(ctx: typer.Context) -> None:
        run_action(ctx, "doctor", SimpleNamespace(), execute)

    @app.command("setup", help="Seleccionar fuentes, flujo de desarrollo y entorno local.")
    def cmd_setup(ctx: typer.Context) -> None:
        state = get_state(ctx)
        run_action(ctx, "setup", SimpleNamespace(), execute, prompts=not state.no_input)

    @app.command("init", help="Guardar serie y flujo en un proyecto existente.")
    def cmd_init(
        ctx: typer.Context,
        path: Annotated[Optional[Path], typer.Argument()] = None,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = ...,  # type: ignore[assignment]
        workflow: Annotated[str, typer.Option("--workflow", help="auto decide según la tarea. También acepta un flujo fijo.")] = "auto",
        steps: Annotated[str, typer.Option("--steps")] = "",
    ) -> None:
        ns = SimpleNamespace(path=path or Path.cwd(), odoo_version=odoo_version, workflow=workflow, steps=steps)
        run_action(ctx, "init", ns, execute)

    @app.command("install", help="Detectar asistentes e instalar guías opcionales.")
    def cmd_install(
        ctx: typer.Context,
        agent: Annotated[Optional[list[AgentChoice]], typer.Option("--agent", help="Elige un cliente. Se puede repetir.")] = None,
        local: Annotated[bool, typer.Option("--local", help="Limitar a esta carpeta de proyecto.")] = False,
        skills: Annotated[bool, typer.Option("--skills", help="Instalar únicamente la guía de entrada.")] = False,
        detected: Annotated[bool, typer.Option("--detected", help="Elegir los clientes detectados.")] = False,
        yes: Annotated[bool, typer.Option("--yes", help="Confirmar la selección de --detected.")] = False,
        update: Annotated[bool, typer.Option("--update", help="Actualizar copias gestionadas sin ediciones propias.")] = False,
    ) -> None:
        state = get_state(ctx)
        agents = [a.value for a in agent] if agent else None
        ns = SimpleNamespace(agent=agents, local=local, skills=skills, detected=detected, yes=yes, update=update)
        run_action(ctx, "install", ns, install_guides, prompts=not state.no_input)

    @app.command("update", help="Revisar o sincronizar las guías de los asistentes instalados.")
    def cmd_update(
        ctx: typer.Context,
        agent: Annotated[Optional[list[AgentChoice]], typer.Option("--agent", help="Elige un cliente. Se puede repetir.")] = None,
        local: Annotated[bool, typer.Option("--local", help="Limitar a esta carpeta de proyecto.")] = False,
        apply: Annotated[bool, typer.Option("--apply", help="Aplicar las actualizaciones de las copias gestionadas.")] = False,
    ) -> None:
        agents = [a.value for a in agent] if agent else None
        ns = SimpleNamespace(agent=agents, local=local, apply=apply)
        run_action(ctx, "update", ns, execute)

    @app.command("sources", help="Localizar fuentes de Odoo o consultar series registradas.")
    def cmd_sources(
        ctx: typer.Context,
        folder: Annotated[str, typer.Argument()] = "",
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = "",
        register: Annotated[bool, typer.Option("--register", help="Guardar rutas validadas para futuros usos.")] = False,
    ) -> None:
        ns = SimpleNamespace(folder=folder, odoo_version=odoo_version, register=register)
        run_action(ctx, "sources", ns, execute)

    @app.command("workflow", help="Mostrar, elegir o personalizar el flujo de trabajo.")
    def cmd_workflow(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        choose: Annotated[str, typer.Option("--choose")] = "",
        steps: Annotated[str, typer.Option("--steps", help="Pasos separados por comas, en el orden deseado.")] = "",
        record_count: Annotated[int, typer.Option("--record-count")] = 0,
        config: Annotated[Optional[Path], typer.Option("--config")] = None,
        save: Annotated[Optional[Path], typer.Option("--save", help="Crear un archivo de preferencias sin sobrescribir.")] = None,
    ) -> None:
        ns = SimpleNamespace(
            task=task, no_project=no_project, choose=choose, steps=steps,
            record_count=record_count, config=config, save=save,
        )
        run_action(ctx, "workflow", ns, execute, uses_project=True, needs_series=False)
