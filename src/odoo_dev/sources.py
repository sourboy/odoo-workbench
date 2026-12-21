"""Resolve local Odoo sources by release.py, never by folder name alone."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .guidance import SUPPORTED, major_version
from .inventory import checkout_series, read_source


def series(value):
    return f"{major_version(value)}.0"


def registry_path():
    return Path(os.environ.get("ODOO_DEV_SOURCES", "~/.config/odoo-dev/sources.json")).expanduser()


def registered():
    path = registry_path()
    data = json.loads(read_source(path)) if path.exists() else {}
    if not isinstance(data, dict) or any(k != series(k) or not isinstance(v, str)
                                        or not Path(v).is_absolute() for k, v in data.items()):
        raise ValueError("Registro de fuentes inválido. Revisa ODOO_DEV_SOURCES.")
    return data


def source_root(path, target=None):
    root = Path(path).expanduser().resolve()
    if (root / "release.py").is_file() and root.name == "odoo":
        root = root.parent
    try:
        observed = checkout_series(root / "odoo/release.py")
    except (ValueError, OSError, RecursionError, SyntaxError) as exc:
        raise ValueError(f"No se pudo leer odoo/release.py en {root}. Indica la raíz completa.") from exc
    if target and observed != series(target):
        raise ValueError(f"La fuente corresponde a {observed}. Se solicitó {series(target)}.")
    major = major_version(observed)
    core = root / ("odoo/orm/models.py" if major >= 19 else "odoo/models.py")
    for file in (core, root / "odoo/addons/base/__manifest__.py", root / "odoo/addons/base/__init__.py"):
        if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(root):
            raise ValueError(f"Fuente incompleta o enlazada fuera de alcance. Revisar {file}.")
    return observed, root, core


def download_help(target):
    version = series(target)
    return (f"¿Dónde tienes la fuente completa de Odoo {version}? Indica --source RUTA o registra el directorio "
            f"con odoo-dev sources RUTA --register. Si falta, comprueba la rama y descarga con "
            f"git clone --branch {version} --single-branch https://github.com/odoo/odoo.git odoo-{version}")


def resolve_source(version, override=""):
    target = series(version)
    location = override or registered().get(target)
    if not location:
        raise ValueError(download_help(target))
    return source_root(location, target)


def list_sources(folder="", version="", *, register=False):
    paths = registered()
    saved = paths.copy()
    if register and not folder:
        raise ValueError("Indica el directorio de fuentes que deseas registrar.")
    if folder:
        root = Path(folder).expanduser().resolve()
        if not root.is_dir():
            raise ValueError("Indica un directorio de fuentes existente.")
        choices = [root] if (root / "odoo/release.py").is_file() or (root / "release.py").is_file() else [
            p for p in sorted(root.iterdir()) if not p.is_symlink() and (p / "odoo/release.py").is_file()]
        if not choices:
            raise ValueError("Falta odoo/release.py. Usa la raíz de Odoo o la carpeta que contiene las series.")
        discovered = {}
        for choice in choices:
            key, source, _ = source_root(choice)
            if version and key != series(version):
                continue
            if key in discovered:
                raise ValueError(f"Hay dos copias de {key}. Selecciona una explícitamente.")
            discovered[key] = str(source)
        if not discovered:
            raise ValueError(download_help(version))
        if register:
            for key, location in discovered.items():
                if key in paths and paths[key] != location:
                    raise ValueError(f"Ya existe otra ruta para {key}. Revisa {registry_path()} o usa --source.")
            paths.update(discovered)
            file = registry_path()
            file.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=file.parent, delete=False) as temp:
                json.dump(paths, temp, indent=2, sort_keys=True)
                temp.write("\n")
            Path(temp.name).replace(file)
        else:
            paths = discovered
    selected = [series(version)] if version else [series(v) for v in SUPPORTED]
    found, missing, problems = {}, [], []
    for key in selected:
        if key not in paths:
            missing.append(key)
            continue
        try:
            _, source, _ = source_root(paths[key], key)
            found[key] = str(source)
        except (OSError, ValueError) as exc:
            problems.append(str(exc))
    return {"sources": found, "missing": missing, "problems": problems,
            "registered": bool(found) and (register or all(saved.get(k) == v for k, v in found.items())),
            "ok": not problems and not (version and missing),
            "instructions": [download_help(v) for v in missing]}
