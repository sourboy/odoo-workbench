"""Knowledge, skills, wiki, learning, local AI and API tool commands."""
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

import typer

from ... import api
from ...cli_help import UsageError
from ...learning import execute as execute_learning
from ...wiki import execute as execute_wiki
from ..dispatch import execute
from ..runtime import OdooTyper, run_action


OperationChoice = Literal[tuple(api.OPERATIONS)]  # type: ignore[valid-type]


def _build_wiki_app() -> OdooTyper:
    subapp = OdooTyper(help="Documentar, revisar o buscar casos privados por versión.")

    @subapp.command("new", help="Crear un borrador sin sobrescribir.")
    def cmd_new(
        ctx: typer.Context,
        directory: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")],
        case_id: Annotated[str, typer.Option("--id")],
        title: Annotated[str, typer.Option("--title")],
    ) -> None:
        ns = SimpleNamespace(mode="new", directory=directory, odoo_version=odoo_version, id=case_id, title=title)
        run_action(ctx, "wiki", ns, execute_wiki)

    @subapp.command("check", help="Revisar estructura y enlaces.")
    def cmd_check(ctx: typer.Context, directory: Annotated[Path, typer.Argument()]) -> None:
        run_action(ctx, "wiki", SimpleNamespace(mode="check", directory=directory), execute_wiki)

    @subapp.command("index", help="Mostrar índice Markdown.")
    def cmd_index(ctx: typer.Context, directory: Annotated[Path, typer.Argument()]) -> None:
        run_action(ctx, "wiki", SimpleNamespace(mode="index", directory=directory), execute_wiki)

    @subapp.command("search", help="Buscar antecedentes en una serie.")
    def cmd_search(
        ctx: typer.Context,
        directory: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")],
        query: Annotated[str, typer.Option("--query")],
        commit: Annotated[str, typer.Option("--commit")] = "",
    ) -> None:
        ns = SimpleNamespace(mode="search", directory=directory, odoo_version=odoo_version, query=query, commit=commit)
        run_action(ctx, "wiki", ns, execute_wiki)

    return subapp


def _build_learn_app() -> OdooTyper:
    subapp = OdooTyper(help="Aprender de notas locales de Obsidian mediante controles por serie.")

    @subapp.command("enable", help="Activar una carpeta privada por serie y comprobarla.")
    def cmd_enable(
        ctx: typer.Context,
        directory: Annotated[Path, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")],
    ) -> None:
        ns = SimpleNamespace(mode="enable", directory=directory, odoo_version=odoo_version)
        run_action(ctx, "learn", ns, execute_learning)

    @subapp.command("sync", help="Volver a comprobar las notas y las fuentes sin guardar su contenido.")
    def cmd_sync(
        ctx: typer.Context,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = "",
    ) -> None:
        run_action(ctx, "learn", SimpleNamespace(mode="sync", odoo_version=odoo_version), execute_learning)

    @subapp.command("status", help="Consultar el estado sin leer las notas.")
    def cmd_status(
        ctx: typer.Context,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")] = "",
    ) -> None:
        run_action(ctx, "learn", SimpleNamespace(mode="status", odoo_version=odoo_version), execute_learning)

    @subapp.command("disable", help="Desactivar la carpeta de una serie.")
    def cmd_disable(
        ctx: typer.Context,
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version")],
    ) -> None:
        run_action(ctx, "learn", SimpleNamespace(mode="disable", odoo_version=odoo_version), execute_learning)

    return subapp


def register(app: OdooTyper) -> None:
    app.add_typer(_build_wiki_app(), name="wiki")
    app.add_typer(_build_learn_app(), name="learn")

    @app.command("search", help="Buscar guías por tarea o síntoma.")
    def cmd_search(
        ctx: typer.Context,
        task: Annotated[str, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
    ) -> None:
        run_action(ctx, "search", SimpleNamespace(task=task, odoo_version=odoo_version, no_project=no_project), execute, uses_project=True)

    @app.command("read", help="Leer una guía, sección o referencia.")
    def cmd_read(
        ctx: typer.Context,
        skill: Annotated[str, typer.Argument()],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        reference: Annotated[Optional[str], typer.Option("--reference")] = None,
        section: Annotated[Optional[str], typer.Option("--section")] = None,
    ) -> None:
        if reference and section:
            raise UsageError("Estas opciones son incompatibles. Elige solo una.")
        ns = SimpleNamespace(skill=skill, odoo_version=odoo_version, no_project=no_project, reference=reference, section=section)
        run_action(ctx, "read", ns, execute, uses_project=True)

    @app.command("ask", help="Consultar sugerencias locales con Ollama usando evidencia de Odoo Dev.")
    def cmd_ask(
        ctx: typer.Context,
        question: Annotated[str, typer.Argument(help="Pregunta concreta sobre desarrollo o diagnóstico Odoo.")],
        odoo_version: Annotated[str, typer.Option("-v", "--odoo-version", help="Serie de Odoo. Si la omites se usa el perfil del proyecto.")] = "",
        no_project: Annotated[bool, typer.Option("--no-project", help="Ignorar las preferencias de odoo-dev init.")] = False,
        model: Annotated[str, typer.Option("--model", help="Modelo local de Ollama (por defecto qwen2.5-coder:3b).")] = "",
        host: Annotated[str, typer.Option("--host", help="URL local de Ollama en loopback (por defecto http://127.0.0.1:11434).")] = "",
        timeout: Annotated[int, typer.Option("--timeout", help="Tiempo máximo en segundos (5–180).")] = 45,
    ) -> None:
        ns = SimpleNamespace(
            question=question, odoo_version=odoo_version, no_project=no_project,
            model=model, host=host, timeout=timeout,
        )
        run_action(ctx, "ask", ns, execute, uses_project=True)

    @app.command("instructions", help="Mostrar las instrucciones portátiles para agentes.")
    def cmd_instructions(ctx: typer.Context) -> None:
        run_action(ctx, "instructions", SimpleNamespace(), execute)

    @app.command("tools", help="Listar operaciones y argumentos disponibles.")
    def cmd_tools(ctx: typer.Context) -> None:
        run_action(ctx, "tools", SimpleNamespace(), execute)

    @app.command("call", help="Consultar una operación con argumentos JSON.")
    def cmd_call(
        ctx: typer.Context,
        name: Annotated[OperationChoice, typer.Argument()],
        arguments: Annotated[str, typer.Argument()] = "{}",
    ) -> None:
        run_action(ctx, "call", SimpleNamespace(name=name, arguments=arguments), execute)
