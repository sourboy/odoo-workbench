"""Public CLI adapter package (Typer + Rich)."""
from .app import app, create_app, main, parser
from .dispatch import call, execute

__all__ = ["app", "call", "create_app", "execute", "main", "parser"]
