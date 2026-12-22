"""
odoo-skills-mcp setup — prints ready-to-paste editor configs.

Usage:
    odoo-skills-mcp setup           # interactive menu
    odoo-skills-mcp setup vscode    # VS Code / Copilot only
    odoo-skills-mcp setup cursor    # Cursor only
    odoo-skills-mcp setup claude    # Claude Desktop only
    odoo-skills-mcp setup windsurf  # Windsurf only
    odoo-skills-mcp setup zed      # Zed only
    odoo-skills-mcp setup all      # print all at once
"""

from __future__ import annotations

import json
import platform
import shutil
import sys
from pathlib import Path


def _detect_binary() -> str:
    """Return the absolute path to the running odoo-skills-mcp binary."""
    # Prefer the binary next to the current Python (same venv)
    venv = Path(sys.executable).parent
    candidate = venv / "odoo-skills-mcp"
    if candidate.exists():
        return str(candidate.resolve())
    # Fallback: search PATH
    binary = shutil.which("odoo-skills-mcp")
    if binary:
        return str(Path(binary).resolve())
    return str(candidate)


def _detect_skills_dir() -> str:
    """Return the absolute path to the skills/ directory."""
    from odoo_dev.api import _find_default_skills_dir
    return str(_find_default_skills_dir().resolve())


def _vscode_json(binary: str, skills_dir: str) -> str:
    """VS Code / GitHub Copilot — .vscode/mcp.json"""
    return json.dumps({
        "servers": {
            "odoo-skills": {
                "type": "stdio",
                "command": binary,
                "env": {"ODOO_SKILLS_DIR": skills_dir},
            }
        }
    }, indent=2)


def _cursor_json(binary: str, skills_dir: str) -> str:
    """Cursor — .cursor/mcp.json"""
    return json.dumps({
        "mcpServers": {
            "odoo-skills": {
                "command": binary,
                "env": {"ODOO_SKILLS_DIR": skills_dir},
            }
        }
    }, indent=2)


def _claude_json(binary: str, skills_dir: str) -> str:
    """Claude Desktop — claude_desktop_config.json"""
    return json.dumps({
        "mcpServers": {
            "odoo-skills": {
                "command": binary,
                "env": {"ODOO_SKILLS_DIR": skills_dir},
            }
        }
    }, indent=2)


def _windsurf_json(binary: str, skills_dir: str) -> str:
    """Windsurf — mcp_config.json"""
    return json.dumps({
        "mcpServers": {
            "odoo-skills": {
                "command": binary,
                "env": {"ODOO_SKILLS_DIR": skills_dir},
            }
        }
    }, indent=2)


def _zed_json(binary: str, skills_dir: str) -> str:
    """Zed — settings.json"""
    return json.dumps({
        "context_servers": {
            "odoo-skills": {
                "command": {
                    "path": binary,
                    "args": [],
                    "env": {"ODOO_SKILLS_DIR": skills_dir},
                }
            }
        }
    }, indent=2)


def _claude_config_path() -> str:
    system = platform.system()
    if system == "Darwin":
        return "~/Library/Application Support/Claude/claude_desktop_config.json"
    elif system == "Windows":
        return "%APPDATA%\\Claude\\claude_desktop_config.json"
    return "~/.config/claude/claude_desktop_config.json"


def _windsurf_config_path() -> str:
    system = platform.system()
    if system == "Darwin":
        return "~/.codeium/windsurf/mcp_config.json"
    elif system == "Windows":
        return "%HOMEPATH%\\.codeium\\windsurf\\mcp_config.json"
    return "~/.codeium/windsurf/mcp_config.json"


# ── Formatters ─────────────────────────────────────────────────────────────────

EDITORS = {
    "vscode": {
        "title": "VS Code / GitHub Copilot",
        "file": ".vscode/mcp.json (in your project root)",
        "gen": _vscode_json,
    },
    "cursor": {
        "title": "Cursor",
        "file": ".cursor/mcp.json (project) or ~/.cursor/mcp.json (global)",
        "gen": _cursor_json,
    },
    "claude": {
        "title": "Claude Desktop",
        "file_fn": _claude_config_path,
        "gen": _claude_json,
    },
    "windsurf": {
        "title": "Windsurf",
        "file_fn": _windsurf_config_path,
        "gen": _windsurf_json,
    },
    "zed": {
        "title": "Zed",
        "file": ".zed/settings.json (project) or ~/.config/zed/settings.json",
        "gen": _zed_json,
    },
}


def _print_block(key: str, binary: str, skills_dir: str) -> None:
    info = EDITORS[key]
    title = info["title"]
    file_path = info.get("file") or info["file_fn"]()
    content = info["gen"](binary, skills_dir)

    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"  File: {file_path}")
    print(f"{'─' * 60}")
    print(content)
    print()


def _print_header(binary: str, skills_dir: str) -> None:
    print()
    print("╔══════════════════════════════════════════════════════════╗")
    print("║        Odoo Workbench (odoo-skills-mcp) — Setup          ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()
    print(f"  Binary:     {binary}")
    print(f"  Skills dir: {skills_dir}")
    print(f"  OS:         {platform.system()} {platform.machine()}")
    print(f"  Python:     {sys.version.split()[0]}")
    print()
    print("  Copy the JSON block for your editor and paste it into")
    print("  the config file shown. Then reload the editor.")


def run_setup(args: list[str] | None = None) -> None:
    if not args and sys.stdin.isatty():
        from odoo_dev.onboarding import setup
        print(setup())
    binary = _detect_binary()
    skills_dir = _detect_skills_dir()

    target = (args[0].lower() if args else "").strip()

    _print_header(binary, skills_dir)

    if target == "all":
        for key in EDITORS:
            _print_block(key, binary, skills_dir)
        return

    if target in EDITORS:
        _print_block(target, binary, skills_dir)
        return

    # Interactive: show menu
    if not target:
        print()
        keys = list(EDITORS.keys())
        for i, key in enumerate(keys, 1):
            print(f"  [{i}] {EDITORS[key]['title']}")
        print(f"  [a] All editors")
        print(f"  [q] Quit")
        print()

        try:
            choice = input("  Select editor (1-5, a, q): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if choice == "q":
            return
        if choice == "a":
            for key in EDITORS:
                _print_block(key, binary, skills_dir)
            return
        if choice.isdigit() and 1 <= int(choice) <= len(keys):
            _print_block(keys[int(choice) - 1], binary, skills_dir)
            return

        print(f"  Unknown choice: {choice}")
        return

    # Unknown argument
    print(f"\n  Unknown editor: '{target}'")
    print(f"  Available: {', '.join(EDITORS.keys())}, all")
