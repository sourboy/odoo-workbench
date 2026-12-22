"""Build a standalone native Odoo Dev CLI bundle with PyInstaller and verify bundled assets."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]

# Every filesystem asset read via Path(__file__) inside src/odoo_dev/.
BUNDLED_DATA: tuple[tuple[str, str], ...] = (
    ("skills", "odoo_dev/skills"),
    ("docs/manual-de-uso.md", "odoo_dev"),
    ("src/odoo_dev/widget_catalog.json", "odoo_dev"),
    ("src/odoo_dev/odoo-dev/SKILL.md", "odoo_dev/odoo-dev"),
    ("src/odoo_dev/checksums.py", "odoo_dev"),
    ("src/odoo_dev/guard_files", "odoo_dev/guard_files"),
    ("src/odoo_dev/panel_files", "odoo_dev/panel_files"),
    ("src/odoo_dev/graphify_worker.py", "odoo_dev"),
)

EXCLUDED_OPTIONAL = ("mcp", "docker")
ENTRYPOINT_SOURCE = "from odoo_dev.cli import main\n\nif __name__ == '__main__':\n    main()\n"


def platform_tag() -> str:
    system = platform.system().lower() or "unknown"
    machine = platform.machine().lower() or "unknown"
    return f"{system}-{machine}"


def validate_assets(root: Path = ROOT) -> list[tuple[Path, str]]:
    resolved: list[tuple[Path, str]] = []
    missing: list[str] = []
    for rel, dest in BUNDLED_DATA:
        source = (root / rel).resolve()
        if not source.is_relative_to(root.resolve()) or not source.exists():
            missing.append(rel)
        else:
            resolved.append((source, dest))
    if missing:
        raise FileNotFoundError("Missing bundled assets: " + ", ".join(missing))
    return resolved


def pyinstaller_command(
    entrypoint: Path,
    dist_dir: Path,
    work_dir: Path,
    spec_dir: Path,
    *,
    root: Path = ROOT,
    onefile: bool = False,
) -> list[str]:
    assets = validate_assets(root)
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile" if onefile else "--onedir",
        "--name",
        "odoo-dev",
        "--paths",
        str((root / "src").resolve()),
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        "--copy-metadata",
        "odoo-dev-toolkit",
        "--collect-submodules",
        "odoo_dev",
        "--collect-submodules",
        "typer",
        "--collect-all",
        "textual",
    ]
    for module in EXCLUDED_OPTIONAL:
        cmd.extend(["--exclude-module", module])
    for source, dest in assets:
        cmd.extend(["--add-data", f"{source}{os.pathsep}{dest}"])
    cmd.append(str(entrypoint))
    return cmd


def executable_path(dist_dir: Path, *, onefile: bool = False) -> Path:
    suffix = ".exe" if os.name == "nt" else ""
    if onefile:
        return dist_dir / f"odoo-dev{suffix}"
    return dist_dir / "odoo-dev" / f"odoo-dev{suffix}"


def smoke_test(binary: Path) -> dict[str, object]:
    """Verify the built executable runs offline and locates every bundled asset."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        env = {
            **os.environ,
            "HOME": str(root),
            "USERPROFILE": str(root),
            "NO_COLOR": "1",
            "ODOO_DEV_SOURCES": str(root / "sources.json"),
        }
        checks = (
            ("version", ["--version"]),
            ("doctor", ["doctor", "--json"]),
            ("docs", ["docs", "vistas", "--json"]),
            ("ux", ["ux", "cobranza", "-v", "19", "--format", "compact"]),
            ("guard", ["guard", str(root / "guard_out"), "-v", "19", "--dry-run", "--format", "compact"]),
            ("install", ["install", "--skills", "--agent", "kiro", "--local", "--dry-run", "--format", "compact"]),
        )
        results: dict[str, str] = {}
        for label, args in checks:
            proc = subprocess.run(
                [str(binary), *args],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"Smoke test '{label}' failed ({proc.returncode}): {proc.stderr or proc.stdout}")
            if label == "doctor":
                payload = json.loads(proc.stdout)
                if payload.get("skills", 0) < 40:
                    raise RuntimeError("Bundled skills catalog missing in native build.")
            elif label in ("ux", "guard", "install"):
                payload = json.loads(proc.stdout)
                if not payload.get("ok"):
                    raise RuntimeError(f"Smoke test '{label}' returned ok=False.")
            results[label] = "ok"
        return results


def build(output_dir: Path, *, root: Path = ROOT, onefile: bool = False, check_only: bool = False) -> dict[str, object]:
    assets = validate_assets(root)
    target_dir = output_dir.resolve() / platform_tag()
    binary = executable_path(target_dir, onefile=onefile)
    if check_only:
        sample = pyinstaller_command(
            Path("<temp>/odoo_dev_entry.py"),
            target_dir,
            Path("<temp>/work"),
            Path("<temp>/spec"),
            root=root,
            onefile=onefile,
        )
        return {
            "ok": True,
            "mode": "check",
            "platform": platform_tag(),
            "assets": [rel for rel, _ in BUNDLED_DATA],
            "asset_count": len(assets),
            "target_binary": str(binary),
            "command": sample,
        }

    try:
        import PyInstaller  # noqa: F401
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "PyInstaller is required for native builds. Run: uv run --locked --inexact --group bundle python scripts/build_native.py"
        ) from exc

    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory() as tmp:
        stage = Path(tmp).resolve()
        entry = stage / "odoo_dev_entry.py"
        entry.write_text(ENTRYPOINT_SOURCE, encoding="utf-8")
        cmd = pyinstaller_command(entry, target_dir, stage / "work", stage / "spec", root=root, onefile=onefile)
        subprocess.run(cmd, cwd=root, check=True)

    if not binary.is_file():
        raise RuntimeError(f"Expected native binary not found: {binary}")
    smoke = smoke_test(binary)
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    return {
        "ok": True,
        "mode": "built",
        "platform": platform_tag(),
        "binary": str(binary),
        "sha256": digest,
        "assets": [rel for rel, _ in BUNDLED_DATA],
        "smoke_tests": smoke,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=ROOT / "dist" / "native",
                        help="Destination folder for the native bundle.")
    parser.add_argument("--onefile", action="store_true",
                        help="Build a single-file binary instead of an onedir bundle.")
    parser.add_argument("--check", "--dry-run", dest="check_only", action="store_true",
                        help="Validate bundled assets and print the build plan without running PyInstaller.")
    args = parser.parse_args(argv)
    report = build(args.outdir, onefile=args.onefile, check_only=args.check_only)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
