"""Build local workspaces. Discovery never imports Odoo, runs Git or contacts a database."""
import json
import os
from pathlib import Path
import re
import secrets
import shlex
from tempfile import NamedTemporaryFile

from .hub import ENVIRONMENT_DOC, project_ai_files, workspace_environment_md
from .inventory import manifest, read_source
from .project_profile import PROFILE as PROJECT_PROFILE, profile as build_project_profile
from .sources import resolve_source, series

WINDOWS = os.name == "nt"
LAUNCHER = "odoo-local.ps1" if WINDOWS else "odoo-local"
PYTHON = ".venv/Scripts/python.exe" if WINDOWS else ".venv/bin/python"
HOME = "~/OdooProjects"
MARKER = ".odoo-dev.json"
FOLDERS = ("addons/custom", "addons/shared", "addons/enterprise", "addons/oca", "addons/third-party", "config", "data", "backups")
DOCKER_FOLDERS = ("addons/custom", "addons/shared", "addons/enterprise", "addons/oca", "addons/third-party", "config", "backups")
IN_PLACE_ALLOWED = frozenset({".git", ".DS_Store"})
SUPPORTED = ("17.0", "18.0", "19.0")


def _launcher_name():
    return "odoo-local.ps1" if WINDOWS else "odoo-local"


def _path(value):
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError("Indica una ruta local válida.")
    path = Path(value).expanduser().resolve()
    if any(c in str(path) for c in ",%\n\r\t") or str(path).strip() != str(path):
        raise ValueError(f"Elige una ruta sin comas, porcentajes, tabulaciones ni saltos de línea. Revisa {path!r}.")
    return path


def _port(value):
    if type(value) is not int or not 1024 <= value <= 65535:
        raise ValueError("Indica un puerto entre 1024 y 65535.")
    return value


def inventory(home=HOME):
    base = _path(home)
    projects = []
    if base.exists():
        for folder in sorted(base.iterdir()):
            file = folder / MARKER
            if folder.is_symlink() or not file.is_file():
                continue
            try:
                spec = json.loads(read_source(file))
                row = {key: spec[key] for key in ("name", "series", "database", "port")}
                _port(row["port"])
                if not all(isinstance(row[k], str) for k in ("name", "series", "database")):
                    raise ValueError
                row["mode"] = spec.get("mode", "local")
                if row["mode"] not in ("local", "docker"):
                    raise ValueError
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"Revisa el registro de proyecto {file}.") from exc
            projects.append(dict(row, root=str(folder)))
    return {"home": str(base), "projects": projects}


def _modules(folder, version, names, warnings, *, native=False):
    if not folder.is_dir():
        raise ValueError(f"Falta la carpeta de addons {folder}.")
    head = folder / ".git/HEAD"
    if not native and head.is_file() and not (folder / ".git").is_symlink():
        branch = re.fullmatch(r"ref: refs/heads/(\d+\.\d+)", read_source(head).strip())
        if branch and branch[1] != version:
            raise ValueError(f"Rama {branch[1]} incompatible con {version} en {folder}.")
    count = unknown = packages = 0
    for addon in sorted(folder.iterdir()):
        if addon.name.startswith("."):
            continue
        file = addon / "__manifest__.py"
        if not file.is_file():
            continue
        if addon.is_symlink() or file.is_symlink():
            raise ValueError(f"Revisa el enlace de {addon}.")
        if addon.name in names:
            raise ValueError(f"Addon duplicado {addon.name} en {names[addon.name]} y {folder}.")
        if not native:
            try:
                hint = manifest(file)["series_hint"]
            except (SyntaxError, ValueError, TypeError) as exc:
                raise ValueError(f"No se pudo comprobar el manifiesto literal {file}.") from exc
            if hint and hint != version:
                raise ValueError(f"{file} declara {hint}. El proyecto requiere {version}.")
            if not hint:
                unknown += 1
        names[addon.name] = folder
        count += 1
        packages += (addon / "__init__.py").is_file()
    if count and not packages:
        raise ValueError(f"{folder} necesita al menos un addon con __init__.py y __manifest__.py.")
    if unknown:
        warnings.append(f"{folder} contiene {unknown} manifiestos sin serie explícita. Verifica el origen y el commit.")
    return count


def _discover(root, spec, *, existing):
    version, source, _ = resolve_source(spec["series"], spec["source"])
    for required in ("odoo/__main__.py", "requirements.txt"):
        if not (source / required).is_file():
            raise ValueError(f"Fuente incompleta. Falta {source / required}.")
    if root.is_relative_to(source):
        raise ValueError("Crea los proyectos fuera de la fuente de Odoo.")
    names, paths, warnings = {}, [], []
    if existing:
        if (root / "docs").is_symlink():
            raise ValueError(f"Se requiere una carpeta local sin enlaces en {root / 'docs'}.")
        for sub in ("addons", *FOLDERS):
            dest = root / sub
            if dest.is_symlink() or not dest.is_dir():
                raise ValueError(f"Se requiere una carpeta local sin enlaces en {dest}.")
    for folder in (source / "addons", source / "odoo/addons"):
        if folder.is_dir() and _modules(folder, version, names, warnings, native=True):
            paths.append(folder)
    if "web" not in names:
        raise ValueError("Falta el addon web. Indica la distribución completa de Odoo.")
    if existing:
        extra = root / "data/addons" / version
        if extra.is_symlink() or extra.parent.is_symlink() or (
                extra.is_dir() and any(extra.glob("*/__manifest__.py"))):
            raise ValueError(f"Odoo añade {extra} automáticamente. Revisa los addons fuera de las rutas gestionadas.")
    bundled = "web_enterprise" in names
    enterprise = _path(spec["enterprise"]) if spec["enterprise"] else root / "addons/enterprise"
    if spec["enterprise"] and existing and any(not p.name.startswith(".") for p in (root / "addons/enterprise").iterdir()):
        raise ValueError("Ya hay una ruta Enterprise externa. Deja vacía addons/enterprise.")
    if spec["enterprise"] or (existing and any(p for p in enterprise.iterdir() if not p.name.startswith("."))):
        if bundled:
            raise ValueError("La fuente ya incluye web_enterprise. Evita una segunda copia de Enterprise.")
        _modules(enterprise, version, names, warnings)
        if "web_enterprise" not in names:
            raise ValueError(f"Indica la carpeta que contiene web_enterprise. Revisa {enterprise}.")
        paths.insert(0, enterprise)
    edition = "enterprise-integrado" if bundled else "enterprise-externo" if "web_enterprise" in names else "community"
    if spec["community_only"] and edition != "community":
        raise ValueError("Se solicitó Community y hay web_enterprise. Selecciona una fuente Community con --source.")
    if edition != "community":
        warnings.append("Se encontró web_enterprise. Confirma la serie y tu autorización para usar Enterprise.")
    if existing:
        for local_dir, label in ((root / "addons/custom", "custom"), (root / "addons/shared", "shared")):
            if any(local_dir.glob("*/*/__manifest__.py")):
                raise ValueError(f"Hay addons anidados en {label}. Usa addons/{label}/mi_modulo directamente.")
            if _modules(local_dir, version, names, warnings):
                paths.append(local_dir)
    if spec.get("shared"):
        ext_shared = _path(spec["shared"])
        if not _modules(ext_shared, version, names, warnings):
            raise ValueError(f"Se esperaba al menos un addon reutilizable directamente debajo de {ext_shared}.")
        paths.append(ext_shared)
    repos = [_path(p) for p in spec["oca"]]
    if existing:
        for category in ("oca", "third-party"):
            parent = root / "addons" / category
            for repo in sorted(parent.iterdir()):
                if repo.name.startswith(".") or not repo.is_dir():
                    continue
                if repo.is_symlink():
                    raise ValueError(f"Usa una ruta explícita para el repositorio enlazado {repo}.")
                repos.append(repo)
    for repo in repos:
        if not _modules(repo, version, names, warnings):
            raise ValueError(f"Se esperaba un repositorio con addons directamente debajo de {repo}.")
        paths.append(repo)
    if edition == "community" and "web_enterprise" in names:
        raise ValueError("web_enterprise está fuera de la ruta prevista. Verifica la edición y usa --enterprise.")
    for folder in paths:
        _path(folder)
        if root.is_relative_to(folder):
            raise ValueError(f"No crees un proyecto dentro de {folder}.")
    return {"edition": edition, "addons_path": [str(p) for p in paths], "warnings": warnings,
            "addon_count": len(names)}


def _discover_docker(root, spec, *, existing):
    version = spec["series"]
    names, paths, warnings = {}, [root / "addons/custom"], []
    ext_ent = _path(spec["enterprise"]) if spec.get("enterprise") else None
    if existing:
        if (root / "docs").is_symlink():
            raise ValueError(f"Se requiere una carpeta local sin enlaces en {root / 'docs'}.")
        for sub in ("addons", *DOCKER_FOLDERS, ".secrets"):
            dest = root / sub
            if dest.is_symlink() or not dest.is_dir():
                raise ValueError(f"Se requiere una carpeta local sin enlaces en {dest}.")
        for secret_name in ("pg_admin", "odoo_db"):
            sec = root / ".secrets" / secret_name
            if sec.is_symlink() or not sec.is_file():
                raise ValueError(f"Falta el secreto local {sec} o contiene un enlace no permitido.")
        custom = root / "addons/custom"
        if any(custom.glob("*/*/__manifest__.py")):
            raise ValueError("Hay addons anidados en custom. Usa addons/custom/mi_modulo directamente.")
        _modules(custom, version, names, warnings)
        local_shared = root / "addons/shared"
        if any(local_shared.glob("*/*/__manifest__.py")):
            raise ValueError("Hay addons anidados en shared. Usa addons/shared/mi_modulo directamente.")
        if _modules(local_shared, version, names, warnings):
            paths.append(local_shared)
        enterprise = root / "addons/enterprise"
        if ext_ent and any(not p.name.startswith(".") for p in enterprise.iterdir()):
            raise ValueError("Ya hay una ruta Enterprise externa. Deja vacía addons/enterprise.")
        if not ext_ent and any(p for p in enterprise.iterdir() if not p.name.startswith(".")):
            _modules(enterprise, version, names, warnings)
            if "web_enterprise" not in names:
                raise ValueError(f"Indica la carpeta que contiene web_enterprise. Revisa {enterprise}.")
            paths.insert(0, enterprise)
            warnings.append("Se encontró web_enterprise. Confirma la serie y tu autorización para usar Enterprise.")
    if ext_ent:
        _modules(ext_ent, version, names, warnings)
        if "web_enterprise" not in names:
            raise ValueError(f"Indica la carpeta que contiene web_enterprise. Revisa {ext_ent}.")
        paths.insert(0, ext_ent)
        warnings.append("Se encontró web_enterprise. Confirma la serie y tu autorización para usar Enterprise.")
    if spec.get("shared"):
        ext_shared = _path(spec["shared"])
        if not _modules(ext_shared, version, names, warnings):
            raise ValueError(f"Se esperaba al menos un addon reutilizable directamente debajo de {ext_shared}.")
        paths.append(ext_shared)
    ext_repos = [_path(p) for p in spec.get("oca", ())]
    if existing:
        for category in ("oca", "third-party"):
            parent = root / "addons" / category
            for repo in sorted(parent.iterdir()):
                if repo.name.startswith(".") or not repo.is_dir():
                    continue
                if repo.is_symlink():
                    raise ValueError(f"Evita enlaces simbólicos en {repo}.")
                ext_repos.append(repo)
    for repo in ext_repos:
        if not _modules(repo, version, names, warnings):
            raise ValueError(f"Se esperaba un repositorio con addons directamente debajo de {repo}.")
        paths.append(repo)
    for folder in paths:
        if not folder.is_relative_to(root) and root.is_relative_to(_path(folder)):
            raise ValueError(f"No crees un proyecto dentro de {folder}.")
    edition = "enterprise-externo" if ext_ent else ("enterprise-local" if "web_enterprise" in names else "community-docker")
    return {"edition": edition, "addons_path": [str(p) for p in paths], "warnings": warnings,
            "addon_count": len(names)}


def _derive_name(directory):
    raw = Path(directory).expanduser().resolve().name.lower()
    slug = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")[:40]
    if not slug or not re.fullmatch("[a-z][a-z0-9_]{0,39}", slug):
        raise ValueError(
            f"No se pudo derivar un nombre técnico válido desde {raw!r}. "
            "Indica uno explícito con --name, por ejemplo --name mi_tienda."
        )
    return slug


def _check_in_place_dir(raw_dir):
    raw = Path(raw_dir).expanduser()
    if raw.is_symlink():
        raise ValueError(f"Evita enlaces simbólicos en {raw}.")
    root = _path(raw)
    if root == root.parent or root == Path.home().resolve():
        raise ValueError("Elige una subcarpeta dedicada para el proyecto, no la raíz ni tu carpeta personal.")
    if root.exists():
        if not root.is_dir():
            raise ValueError(f"{root} no es una carpeta.")
        if (root / MARKER).exists():
            raise ValueError(f"Ya existe un proyecto en {root}. Usa workspace check .")
        unexpected = [p.name for p in sorted(root.iterdir()) if p.name not in IN_PLACE_ALLOWED]
        if unexpected:
            sample = ", ".join(unexpected[:5])
            raise ValueError(
                f"La carpeta {root} no está vacía ({sample}). "
                "Usa una carpeta vacía o pasa un nombre para crear una subcarpeta."
            )
    return root


def plan(name, version, *, home=HOME, source="", enterprise="", shared="", oca=(), port=None,
         pg_host="127.0.0.1", pg_port=5432, community_only=False, existing=False,
         docker=False, in_place=False, target_dir=None):
    target = series(version)
    if target not in SUPPORTED:
        raise ValueError("El asistente de entornos cubre Odoo 17, 18 y 19.")
    major = target.split(".")[0]
    if in_place:
        raw_target = "." if target_dir is None else target_dir
        if existing:
            raw = Path(raw_target).expanduser()
            if raw.is_symlink():
                raise ValueError(f"Evita enlaces simbólicos en {raw}.")
            root = _path(raw)
        else:
            root = _check_in_place_dir(raw_target)
        if not name:
            name = _derive_name(root)
        if not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9_]{0,39}", name):
            raise ValueError("Usa un nombre breve como tienda_norte, con letras minúsculas, números y guion bajo.")
        base = root.parent
    else:
        if not isinstance(name, str) or not re.fullmatch("[a-z][a-z0-9_]{0,39}", name):
            raise ValueError("Usa un nombre breve como tienda_norte, con letras minúsculas, números y guion bajo.")
        base = _path(home)
        root = base / f"{name}-{target}"
        if root.is_symlink() or (root.exists() and not existing):
            raise ValueError(f"Ya existe {root}. Usa workspace check o elige otro nombre.")
    database = f"{name}_{major}_dev"
    others = [row for row in inventory(base)["projects"] if row["root"] != str(root)]
    used = {p["port"] for p in others}
    if port is None:
        port = int(major) * 1000 + 69
        while port in used or (not docker and port == pg_port):
            port += 1
    if _port(port) in used or (not docker and port == _port(pg_port)) or any(p["database"] == database for p in others):
        raise ValueError("Puerto o base repetidos en esta carpeta. Elige otro nombre o usa --port.")
    if docker:
        if source or community_only or pg_host != "127.0.0.1" or pg_port != 5432:
            raise ValueError("En modo --docker no uses --source, --community-only ni ajustes de PostgreSQL externo.")
        spec = {"mode": "docker", "name": name, "series": target, "database": database, "port": port,
                "project": f"{name}_{major}"}
        if enterprise:
            spec["enterprise"] = str(_path(enterprise))
        if shared:
            spec["shared"] = str(_path(shared))
        if oca:
            spec["oca"] = [str(_path(p)) for p in oca]
        if in_place:
            spec["in_place"] = True
        return {"root": str(root), "environment_doc": str(root / ENVIRONMENT_DOC), "settings": spec,
                **_discover_docker(root, spec, existing=existing),
                "status": "preview", "runtime_validation": "not-run"}
    if pg_host != "127.0.0.1" and not (not WINDOWS and isinstance(pg_host, str) and pg_host.startswith("/")):
        raise ValueError("Usa PostgreSQL local en 127.0.0.1 o el directorio absoluto del socket.")
    _, location, _ = resolve_source(target, source)
    spec = {"name": name, "series": target, "database": database, "port": port,
            "pg_host": pg_host if pg_host == "127.0.0.1" else str(_path(pg_host)), "pg_port": pg_port,
            "source": str(_path(location)), "enterprise": str(_path(enterprise)) if enterprise else "",
            "oca": [str(_path(p)) for p in oca], "community_only": community_only}
    if shared:
        spec["shared"] = str(_path(shared))
    if in_place:
        spec["in_place"] = True
    return {"root": str(root), "environment_doc": str(root / ENVIRONMENT_DOC), "settings": spec,
            **_discover(root, spec, existing=existing),
            "status": "preview", "runtime_validation": "not-run"}


def _config(result, secret):
    s = result["settings"]
    return f"""[options]
admin_passwd = {secret}
addons_path = {','.join(result['addons_path'])}
data_dir = {result['root']}/data
db_host = {s['pg_host']}
db_port = {s['pg_port']}
db_user = {s['database']}
db_name = {s['database']}
dbfilter = ^{s['database']}$
list_db = False
http_interface = 127.0.0.1
http_port = {s['port']}
proxy_mode = False
workers = 0
max_cron_threads = 0
"""


def _ps(value):
    return "'" + value.replace("'", "''") + "'"


def _launcher(spec):
    if WINDOWS:
        demo = "" if spec["series"] == "19.0" else ", '--without-demo=all'"
        return f"""param([ValidateSet('start','init')][string]$Action = 'start')
$ErrorActionPreference = 'Stop'
if ($args.Count -gt 0) {{ throw 'Usa odoo-local.ps1 o bien odoo-local.ps1 init' }}
& odoo-dev workspace check $PSScriptRoot
if ($LASTEXITCODE -ne 0) {{ exit $LASTEXITCODE }}
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
$config = Join-Path $PSScriptRoot 'config/local.conf'
$extra = @()
if ($Action -eq 'init') {{ $extra = @('-i','base','--stop-after-init','--no-http'{demo}) }}
$old = @{{}}
Push-Location -LiteralPath {_ps(spec["source"])}
try {{
    Get-ChildItem Env: | Where-Object Name -match '^(PG|ODOO|OPENERP|PYTHON)' | ForEach-Object {{
        $old[$_.Name] = $_.Value
        [Environment]::SetEnvironmentVariable($_.Name, $null, 'Process')
    }}
    & $python -B -s -m odoo -c $config @extra
    $code = $LASTEXITCODE
}} finally {{
    foreach ($key in $old.Keys) {{ [Environment]::SetEnvironmentVariable($key, $old[$key], 'Process') }}
    Pop-Location
}}
exit $code
"""
    no_demo = "" if spec["series"] == "19.0" else " --without-demo=all"
    return f"""#!/bin/sh
set -eu
cd "$(dirname "$0")"
root=$(pwd -P)
odoo-dev workspace check "$root"
if [ ! -x "$root/.venv/bin/python" ]; then
    echo "Falta Python del proyecto. Sigue los pasos de README.md." >&2
    exit 1
fi
case "$#" in
    0) set -- ;;
    1) if [ "$1" = init ]; then
           set -- -i base{no_demo} --stop-after-init --no-http
       else echo "Usa ./odoo-local o ./odoo-local init" >&2; exit 2; fi ;;
    *) exit 2 ;;
esac
# Un perfil Odoo o PostgreSQL heredado de otra terminal puede apuntar a producción.
cd {shlex.quote(spec['source'])}
exec env -i PATH="$PATH" HOME="$HOME" LANG="${{LANG:-en_US.UTF-8}}" "$root/.venv/bin/python" -B -s -m odoo -c "$root/config/local.conf" "$@"
"""


def _readme(result):
    s = result["settings"]
    db, version = s["database"], s["series"]
    conn = f"-h {shlex.quote(s['pg_host'])} -p {s['pg_port']}"
    compatibility = " 'setuptools<82'" if version == "17.0" else ""
    if WINDOWS:
        return f"""# {s['name']} · Odoo {version}

En PowerShell, comprueba la fuente antes de instalar sus dependencias.

```powershell
py -3.12 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install{compatibility} -r {_ps(str(Path(s['source']) / "requirements.txt"))}
odoo-dev workspace check .
```

En PostgreSQL local prepara el rol sin privilegios y la base vacía `{db}`
de su propiedad en 127.0.0.1, puerto {s['pg_port']}. Usa un archivo privado
`%APPDATA%/postgresql/pgpass.conf`. Restringe el acceso a tu cuenta.
Solo para esa base vacía, ejecuta `./odoo-local.ps1 init`. Después arranca
con `./odoo-local.ps1`. Revisa http://127.0.0.1:{s['port']}/web y cambia
la contraseña inicial. Respeta la política de ejecución de tu equipo.

Desarrolla en `addons/custom`. Al añadir repositorios usa
`odoo-dev workspace refresh .`. Revisa con `odoo-dev preflight .`.
Conserva la configuración local, datos y copias fuera de Git.
"""
    return f"""# {s['name']} · Odoo {version}

Abre una terminal en esta carpeta. Solo lo que programes va en `addons/custom`.
Los repositorios de OCA van en `addons/oca/<repositorio>` y los de proveedores
en `addons/third-party/<repositorio>`. Consulta `odoo-dev workspace guide`
para ver el manual, incluida la instalación de PostgreSQL y el uso de Enterprise.

## Una vez por proyecto

1. Comprueba que confías en la fuente y sus dependencias. Con Python 3.12 y
   los requisitos del sistema instalados, ejecuta cada línea por separado.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install{compatibility} -r {shlex.quote(s['source'] + '/requirements.txt')}
```

2. Usa un administrador de tu PostgreSQL **local** con permiso de crear roles y
   bases. Elige una contraseña única para el rol cuando lo pida `createuser`.
   Si algo ya existe, detente y revisa su propietario antes de reutilizarlo.

```sh
createuser {conn} --no-superuser --no-createdb --no-createrole -P {db}
createdb {conn} -O {db} {db}
psql {conn} -U {db} -d {db} -c 'SELECT current_database(), current_user'
```

3. Configura el acceso del rol en tu archivo privado de PostgreSQL `~/.pgpass`
   (permisos 0600). Consulta el manual para el formato. Solo en una base vacía
   de este proyecto, inicializa Odoo con `./odoo-local init`. Espera que termine.

## Cada día

Arranca con `./odoo-local` y abre http://127.0.0.1:{s['port']}/web .
Cambia la contraseña inicial del administrador en el primer acceso. Detén con Ctrl+C.
Después de añadir o retirar repositorios o tu primer addon, ejecuta
`odoo-dev workspace refresh .` y reinicia. Usa `odoo-dev workspace check .`
para revisar rutas. La comprobación es estática y no se conecta a tu base.

## Antes de entregar

Ejecuta `odoo-dev preflight .` para revisar tu código contra esta fuente.
Si usas Git, añade `--base HEAD` antes del commit o elige el commit de partida.
Sin Git usa `--before RUTA_ANTERIOR`. Pide a la IA el archivo, la línea, el
caso que falla y la prueba que lo demuestra. Repite la comprobación tras corregir.
El análisis local no ejecuta pruebas de Odoo ni autoriza producción.

No subas a Git las credenciales, el filestore, copias de bases ni fuentes privadas.
La plantilla de producción requiere revisión y auditoría antes de cualquier uso.
"""


def _production(spec):
    return f"""# Plantilla INACTIVA para {spec['name']} en {spec['series']}. Preparar en el entorno de destino.
# Revisar la licencia, fijar commits e imagen, probar restauración y aprobar la auditoría de CI.
# [options]
# db_name = NOMBRE_PRODUCCION
# dbfilter = ^NOMBRE_PRODUCCION$
# list_db = False
# db_host = HOST_PRIVADO
# db_user = ROL_RESTRINGIDO
# data_dir = /var/lib/odoo/{spec['name']}
# addons_path = RUTAS_EN_EL_SERVIDOR
# http_interface = 127.0.0.1
# proxy_mode = False
# Activar proxy_mode solo detrás de un proxy de confianza con HTTPS.
# Medir workers, memoria, conexiones y cron en staging antes de asignarlos.
# Inyectar secretos mediante el gestor del entorno. Nunca guardarlos aquí.
"""


def _compose(result):
    s = result["settings"]
    root = Path(result["root"])
    db = s["database"]
    test_db = f"{db}_test"
    mounts = []
    container_paths = []
    for idx, raw in enumerate(result["addons_path"]):
        raw_path = Path(raw)
        target = "/mnt/extra-addons" if raw_path == root / "addons/custom" else f"/mnt/extra-addons-{idx}"
        if raw_path.is_relative_to(root):
            rel = raw_path.relative_to(root).as_posix()
            mounts.append(f"      - ./{rel}:{target}:ro")
        else:
            mounts.append(f"      - {json.dumps(f'{raw_path.as_posix()}:{target}:ro')}")
        container_paths.append(target)
    cmd = ["odoo", "-d", db, f"--db-filter=^{db}$$", "--no-database-list"]
    if len(container_paths) > 1 or container_paths != ["/mnt/extra-addons"]:
        if result["edition"].startswith("enterprise"):
            addons_arg = ",".join([container_paths[0], "/usr/lib/python3/dist-packages/odoo/addons", *container_paths[1:]])
        else:
            addons_arg = "/usr/lib/python3/dist-packages/odoo/addons," + ",".join(container_paths)
        cmd.append(f"--addons-path={addons_arg}")
    cmd_yaml = ", ".join(json.dumps(item) for item in cmd)
    volumes_yaml = "\n".join(["      - odoo-data:/var/lib/odoo", *mounts])
    return f"""# Entorno local endurecido para {s['name']} · Odoo {s['series']}.
# Desarrollo únicamente: para producción fija digests, elimina bind mounts y valida con odoo-dev audit-compose.
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_admin
    secrets: [pg_admin, odoo_db]
    security_opt: ["no-new-privileges:true"]
    configs:
      - source: init_roles
        target: /docker-entrypoint-initdb.d/10-odoo.sql
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "odoo", "-d", "{db}"]
      interval: 2s
      timeout: 3s
      retries: 30

  odoo:
    image: odoo:{s['series']}
    user: odoo
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev
    secrets: [odoo_db]
    depends_on:
      db:
        condition: service_healthy
    environment:
      HOST: db
      USER: odoo
      PASSWORD_FILE: /run/secrets/odoo_db
    command: [{cmd_yaml}]
    ports:
      - "127.0.0.1:${{ODOO_DEV_PORT:-{s['port']}}}:8069"
    volumes:
{volumes_yaml}

volumes:
  postgres-data:
  odoo-data:

secrets:
  pg_admin:
    file: ./.secrets/pg_admin
  odoo_db:
    file: ./.secrets/odoo_db

configs:
  init_roles:
    content: |
      \\set app_password `cat /run/secrets/odoo_db`
      CREATE ROLE odoo LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
      CREATE DATABASE {db} OWNER odoo;
      CREATE DATABASE {test_db} OWNER odoo;
"""


def _docker_launcher(spec):
    db, proj, port = spec["database"], spec["project"], spec["port"]
    test_db = f"{db}_test"
    if WINDOWS:
        demo = "" if spec["series"] == "19.0" else ", '--without-demo=all'"
        return f"""param(
    [ValidateSet('start','init','stop','logs','test')][string]$Action = 'start',
    [string]$Addon = ''
)
$ErrorActionPreference = 'Stop'
& odoo-dev workspace check $PSScriptRoot
if ($LASTEXITCODE -ne 0) {{ exit $LASTEXITCODE }}
$compose = Join-Path $PSScriptRoot 'compose.yaml'
if ($Action -eq 'init') {{
    & docker compose -p '{proj}' -f $compose up -d --wait db
    if ($LASTEXITCODE -ne 0) {{ exit $LASTEXITCODE }}
    & docker compose -p '{proj}' -f $compose run --rm odoo odoo -d '{db}' -i base{demo} --stop-after-init --no-http
    exit $LASTEXITCODE
}}
if ($Action -eq 'stop') {{
    & docker compose -p '{proj}' -f $compose stop
    exit $LASTEXITCODE
}}
if ($Action -eq 'logs') {{
    & docker compose -p '{proj}' -f $compose logs -f odoo
    exit $LASTEXITCODE
}}
if ($Action -eq 'test') {{
    if ($Addon -notmatch '^[a-z][a-z0-9_]*$') {{ throw 'Indica un nombre técnico de addon válido, por ejemplo mi_modulo' }}
    & docker compose -p '{proj}_test' -f $compose up -d --wait db
    if ($LASTEXITCODE -ne 0) {{ exit $LASTEXITCODE }}
    try {{
        & docker compose -p '{proj}_test' -f $compose run --rm odoo odoo -d '{test_db}' -i $Addon{demo} --stop-after-init --test-enable --test-tags "/$Addon"
        $code = $LASTEXITCODE
    }} finally {{
        & docker compose -p '{proj}_test' -f $compose down
    }}
    exit $code
}}
& docker compose -p '{proj}' -f $compose up -d --wait db
if ($LASTEXITCODE -ne 0) {{ exit $LASTEXITCODE }}
& docker compose -p '{proj}' -f $compose up -d odoo
if ($LASTEXITCODE -eq 0) {{ Write-Host 'Odoo disponible en http://127.0.0.1:{port}/web/login' }}
exit $LASTEXITCODE
"""
    no_demo = "" if spec["series"] == "19.0" else " --without-demo=all"
    return f"""#!/bin/sh
set -eu
cd "$(dirname "$0")"
root=$(pwd -P)
odoo-dev workspace check "$root"
cmd="${{1:-start}}"
case "$cmd" in
    init)
        docker compose -p {shlex.quote(proj)} -f "$root/compose.yaml" up -d --wait db
        docker compose -p {shlex.quote(proj)} -f "$root/compose.yaml" run --rm odoo odoo \\
            -d {shlex.quote(db)} -i base{no_demo} --stop-after-init --no-http
        ;;
    start)
        docker compose -p {shlex.quote(proj)} -f "$root/compose.yaml" up -d --wait db
        docker compose -p {shlex.quote(proj)} -f "$root/compose.yaml" up -d odoo
        echo "Odoo disponible en http://127.0.0.1:{port}/web/login"
        ;;
    stop)
        docker compose -p {shlex.quote(proj)} -f "$root/compose.yaml" stop
        ;;
    logs)
        docker compose -p {shlex.quote(proj)} -f "$root/compose.yaml" logs -f odoo
        ;;
    test)
        addon="${{2:-}}"
        case "$addon" in
            ''|*[!a-z0-9_]*) echo "Usa ./odoo-local test NOMBRE_ADDON" >&2; exit 2 ;;
        esac
        docker compose -p {shlex.quote(proj + '_test')} -f "$root/compose.yaml" up -d --wait db
        status=0
        docker compose -p {shlex.quote(proj + '_test')} -f "$root/compose.yaml" run --rm odoo odoo \\
            -d {shlex.quote(test_db)} -i "$addon"{no_demo} --stop-after-init --test-enable --test-tags "/$addon" || status=$?
        docker compose -p {shlex.quote(proj + '_test')} -f "$root/compose.yaml" down
        exit "$status"
        ;;
    *)
        echo "Usa ./odoo-local [init|start|stop|logs|test ADDON]" >&2
        exit 2
        ;;
esac
"""


def _docker_readme(result):
    s = result["settings"]
    version = s["series"]
    major = version.split(".")[0]
    run_cmd = "./odoo-local.ps1" if WINDOWS else "./odoo-local"
    shell_name = "PowerShell" if WINDOWS else "terminal"
    return f"""# {s['name']} · Odoo {version} (Docker local endurecido)

Entorno local listo para empezar sin instalar Python ni PostgreSQL en tu equipo.
Requiere **Docker Desktop** o **Docker Engine** con Compose v2.23+.
Abre una {shell_name} en esta carpeta y ejecuta cada paso en orden.

## 1. Inicializar y arrancar por primera vez

```{'powershell' if WINDOWS else 'sh'}
{run_cmd} init
{run_cmd}
```

Abre http://127.0.0.1:{s['port']}/web/login en tu navegador y cambia la contraseña
inicial del administrador. Para detener usa `{run_cmd} stop` y para ver logs `{run_cmd} logs`.

## 2. Crear y probar tu primer módulo

```{'powershell' if WINDOWS else 'sh'}
odoo-dev scaffold addons/custom/mi_modulo -v {major}
odoo-dev validate-addon addons/custom/mi_modulo -v {major}
odoo-dev workspace refresh .
{run_cmd} test mi_modulo
```

Solo tu código propio va en `addons/custom/`. Si clonas repositorios OCA en
`addons/oca/<repo>` o módulos externos en `addons/third-party/<repo>`, ejecuta
`odoo-dev workspace refresh .` y reinicia con `{run_cmd}`.

## 3. Seguridad y paso a producción

Este `compose.yaml` aplica prácticas de endurecimiento local (`user: odoo`,
`cap_drop: [ALL]`, `read_only: true`, `no-new-privileges`, loopback `127.0.0.1`,
rol PostgreSQL sin superusuario y secretos locales en `.secrets/` fuera de Git).
**No se debe promocionar a producción tal cual**: para staging/producción fija
digests de imagen, empaqueta addons en la imagen y audita con
`odoo-dev audit-compose`, `odoo-dev security addons/custom -v {major} --strict`
y `odoo-dev gate` en CI protegido.
"""


def create(result):
    root = Path(result["root"])
    spec = result["settings"]
    launcher_name = _launcher_name()
    if spec.get("in_place"):
        _check_in_place_dir(root)
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    else:
        root.mkdir(mode=0o700, parents=True)
    (root / "docs").mkdir(parents=True, exist_ok=True)
    portable_files = {
        PROJECT_PROFILE: json.dumps(build_project_profile(spec["series"]), indent=2, ensure_ascii=False) + "\n",
        **project_ai_files(spec["name"], spec["series"], spec.get("mode", "local")),
    }
    if spec.get("mode") == "docker":
        for folder in DOCKER_FOLDERS:
            (root / folder).mkdir(parents=True)
        sec_dir = root / ".secrets"
        sec_dir.mkdir(mode=0o700, parents=True)
        for sec_name in ("pg_admin", "odoo_db"):
            sec_path = sec_dir / sec_name
            with sec_path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(secrets.token_hex(24) + "\n")
            if not WINDOWS:
                # 0444 inside a 0700 directory keeps secrets readable by container UID odoo
                # while preventing other host users from traversing .secrets/.
                sec_path.chmod(0o444)
        files = {
            **portable_files,
            ENVIRONMENT_DOC: workspace_environment_md(result),
            "README.md": _docker_readme(result),
            launcher_name: _docker_launcher(spec),
            "compose.yaml": _compose(result),
            "config/production.conf.example": _production(spec),
            ".gitignore": ("/.secrets/\n/backups/\n/addons/shared/\n/addons/enterprise/\n/addons/oca/\n/addons/third-party/\n"
                           "/compose.yaml\n/.odoo-dev.json\n/odoo-local\n/odoo-local.ps1\n/README.md\n/AMBIENTE.md\n"
                           ".env*\n*.log\n__pycache__/\n*.pyc\n*.dump\n*.sql\n"),
            MARKER: json.dumps(spec, indent=2, ensure_ascii=False) + "\n",
        }
        for name, content in files.items():
            path = root / name
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            mode = 0o700 if name == launcher_name else (0o644 if name in portable_files else 0o600)
            path.chmod(mode)
        return dict(result, status="created")
    for folder in FOLDERS:
        (root / folder).mkdir(parents=True)
    config = _config(result, secrets.token_hex(32))
    files = {**portable_files, ENVIRONMENT_DOC: workspace_environment_md(result),
             "README.md": _readme(result), launcher_name: _launcher(spec),
             "config/local.conf": config, "config/production.conf.example": _production(spec),
             ".gitignore": ("/.venv/\n/data/\n/backups/\n/addons/shared/\n/addons/enterprise/\n/addons/oca/\n/addons/third-party/\n"
                            "/config/*\n!/config/production.conf.example\n/.odoo-dev.json\n/odoo-local\n/odoo-local.ps1\n/README.md\n/AMBIENTE.md\n"
                            ".env*\n*.log\n__pycache__/\n*.pyc\n*.dump\n*.sql\n"),
             MARKER: json.dumps(spec, indent=2, ensure_ascii=False) + "\n"}
    for name, content in files.items():
        path = root / name
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        mode = 0o700 if name == launcher_name else (0o644 if name in portable_files else 0o600)
        path.chmod(mode)
    return dict(result, status="created")


def _refresh_environment_doc(root, result):
    env_doc = root / ENVIRONMENT_DOC
    if env_doc.exists() and env_doc.is_symlink():
        raise ValueError(f"No se permite un enlace simbólico en {env_doc}.")
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=root, delete=False) as tmp:
        tmp.write(workspace_environment_md(result))
        staged = Path(tmp.name)
    staged.chmod(0o600)
    staged.replace(env_doc)


def check(directory, *, refresh=False, dry_run=False):
    root = _path(directory)
    if not (root / MARKER).is_file():
        raise ValueError(f"No hay un proyecto de odoo-dev en {root}. Consulta odoo-dev workspace list.")
    saved = json.loads(read_source(root / MARKER))
    launcher_name = _launcher_name()
    in_place = saved.get("in_place", False) if isinstance(saved, dict) else False
    if not isinstance(in_place, bool):
        raise ValueError(f"Revisa el registro local {root / MARKER}.")
    if isinstance(saved, dict) and saved.get("mode") == "docker":
        if (not isinstance(saved.get("name"), str) or not isinstance(saved.get("project"), str)
                or not isinstance(saved.get("enterprise", ""), str)
                or not isinstance(saved.get("shared", ""), str)
                or not isinstance(saved.get("oca", []), list)):
            raise ValueError(f"Revisa el registro local {root / MARKER}.")
        result = plan(saved["name"], saved.get("series"), home=root.parent,
                      port=saved.get("port"), existing=True, docker=True,
                      enterprise=saved.get("enterprise", ""),
                      shared=saved.get("shared", ""),
                      oca=saved.get("oca", ()),
                      in_place=in_place, target_dir=root if in_place else None)
        if result["settings"] != saved or result["root"] != str(root) or _docker_launcher(saved) != read_source(root / launcher_name):
            raise ValueError("La carpeta, el lanzador o los ajustes no corresponden al proyecto Docker original.")
        compose_file = root / "compose.yaml"
        current = read_source(compose_file)
        expected = _compose(result)
        if current != expected:
            if dry_run and refresh:
                return dict(result, status="preview", docker_ready=True)
            if not refresh:
                raise ValueError("Las rutas de addons cambiaron. Revisa los módulos y ejecuta odoo-dev workspace refresh .")
            with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=compose_file.parent, delete=False) as tmp:
                tmp.write(expected)
            Path(tmp.name).replace(compose_file)
            compose_file.chmod(0o600)
        if refresh and not dry_run:
            _refresh_environment_doc(root, result)
        return dict(result, status="refreshed" if refresh and not dry_run else "checked", docker_ready=True)
    if (not isinstance(saved, dict) or not isinstance(saved.get("oca"), list)
            or not isinstance(saved.get("community_only"), bool) or not isinstance(saved.get("source"), str)
            or not isinstance(saved.get("shared", ""), str)):
        raise ValueError(f"Revisa el registro local {root / MARKER}.")
    params = {key: saved.get(key) for key in ("name", "source", "port", "pg_host", "pg_port",
                                                 "enterprise", "oca", "community_only")}
    result = plan(**params, shared=saved.get("shared", ""), version=saved.get("series"),
                  home=root.parent, existing=True,
                  in_place=in_place, target_dir=root if in_place else None)
    if result["settings"] != saved or result["root"] != str(root) or _launcher(saved) != read_source(root / launcher_name):
        raise ValueError("La carpeta, el lanzador o los ajustes no corresponden al proyecto original.")
    file = root / "config/local.conf"
    current = read_source(file)
    secret = re.search(r"^admin_passwd = ([0-9a-f]{64})$", current, re.M)
    expected = _config(result, secret[1] if secret else "")
    if not secret or re.sub(r"^addons_path = .*", "", current, flags=re.M) != re.sub(
            r"^addons_path = .*", "", expected, flags=re.M):
        raise ValueError("Se modificó local.conf fuera de addons_path. Revisa los cambios. Se conserva tu archivo.")
    if current != expected:
        if dry_run and refresh:
            return dict(result, status="preview", python_ready=(root / PYTHON).is_file())
        if not refresh:
            raise ValueError("Las rutas de addons cambiaron. Revisa los módulos y ejecuta odoo-dev workspace refresh .")
        with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=file.parent, delete=False) as tmp:
            tmp.write(expected)
        Path(tmp.name).replace(file)
    if refresh and not dry_run:
        _refresh_environment_doc(root, result)
    return dict(result, status="refreshed" if refresh and not dry_run else "checked",
                python_ready=(root / PYTHON).is_file())


def summary(result):
    if "configured" in result and "core_series" in result:
        if not result["configured"] and not result.get("status"):
            return (f"No hay un Hub multi-proyecto activo todavía.\n"
                    f"Opción 1 (proyecto directo): cd mi_proyecto && odoo-dev workspace init . -v 19 --docker\n"
                    f"Opción 2 (Hub de Arquitecto): odoo-dev workspace hub init {result['default_suggestion']} --preview")
        header_map = {"preview": "Vista previa del Hub sin cambios", "created": "Hub creado y activado",
                      "updated": "Hub actualizado y activado"}
        header = header_map.get(result.get("status", ""), "Estado del Hub multi-proyecto")
        core = ", ".join(sorted(result["core_series"])) or "ninguna registrada"
        ent = ", ".join(result["enterprise_series"]) or "ninguna"
        shared = ", ".join(f"{k} ({v})" for k, v in result["shared_addons"].items() if v) or "0 addons"
        oca = ", ".join(f"{k} ({len(v)})" for k, v in result["oca_repos"].items() if v) or "0 repos"
        lines = [
            f"{header} · {result['hub']}",
            f"Fuentes core · {core} · Enterprise · {ent}",
            f"Catálogo reutilizable · shared-addons: {shared} · OCA: {oca} · Casos wiki: {result['knowledge_cases']}",
            f"Carpeta de proyectos · {result['projects_dir']}",
        ]
        if result.get("environment_doc"):
            lines.append(f"Mapa de tu ambiente completo · {result['environment_doc']}")
        for p in result.get("projects", []):
            lines.append(f"  {p['name']} · {p['series']} · {p.get('mode', 'local')} · {p['database']} · HTTP {p['port']}")
        return "\n".join(lines)
    if "projects" in result:
        return "\n".join([f"Proyectos en {result['home']}"] + [
            f"{p['name']} · {p['series']} · {p.get('mode', 'local')} · {p['database']} · HTTP {p['port']} · {p['root']}"
            for p in result["projects"]])
    s = result["settings"]
    status = {"created": "Creado", "checked": "Rutas comprobadas", "refreshed": "Rutas actualizadas",
              "preview": "Vista previa sin cambios"}[result["status"]]
    env_doc = result.get("environment_doc")
    if s.get("mode") == "docker":
        lines = [f"{status} · {result['root']}", f"Odoo {s['series']} · {result['edition']} (Docker Compose)",
                 f"Base {s['database']} · PostgreSQL 17 interno · HTTP 127.0.0.1:{s['port']}",
                 "Carpetas de addons en orden", *[f"  {path}" for path in result["addons_path"]],
                 *[f"Aviso · {w}" for w in result["warnings"]]]
        if env_doc and result["status"] in ("created", "refreshed"):
            lines.append(f"Mapa de tu ambiente · {env_doc}")
        if result["status"] == "created":
            run_cmd = "./odoo-local.ps1" if WINDOWS else "./odoo-local"
            if not (s.get("in_place") and Path.cwd().resolve() == Path(result["root"])):
                lines.append(f"cd {shlex.quote(result['root'])}")
            lines.append(f"Ejecuta {run_cmd} init y luego {run_cmd} (ver README.md y AMBIENTE.md).")
        return "\n".join(lines)
    lines = [f"{status} · {result['root']}", f"Odoo {s['series']} · {result['edition']}",
             f"Base y rol {s['database']} · PostgreSQL {s['pg_host']}:{s['pg_port']} · HTTP 127.0.0.1:{s['port']}",
             "Carpetas de addons en orden", *[f"  {path}" for path in result["addons_path"]],
             *[f"Aviso · {w}" for w in result["warnings"]]]
    if env_doc and result["status"] in ("created", "refreshed"):
        lines.append(f"Mapa de tu ambiente · {env_doc}")
    if result["status"] == "created":
        if not (s.get("in_place") and Path.cwd().resolve() == Path(result["root"])):
            lines.append(f"cd {shlex.quote(result['root'])}")
        lines.append("Abre README.md y AMBIENTE.md para preparar Python, PostgreSQL y el primer arranque.")
    if result.get("python_ready") is False:
        lines.append("Falta crear .venv. Consulta README.md.")
    return "\n".join(lines)


def review_scope(project, version, source=""):
    """Limit project checks to owned code. Load external providers only through declared dependencies."""
    root = Path(project).expanduser().resolve()
    if not (root / MARKER).is_file():
        if not version:
            raise ValueError("Indica la serie confirmada con -v o selecciona la carpeta de un workspace.")
        return root, series(version), source, ()
    result = check(root)
    settings = result["settings"]
    if version and series(version) != settings["series"]:
        raise ValueError("La versión seleccionada difiere del workspace.")
    custom = root / "addons/custom"
    if settings.get("mode") == "docker":
        extra = tuple(Path(p) for p in result["addons_path"] if Path(p) != custom)
        return custom, settings["series"], source, extra
    location = Path(settings["source"])
    if source and resolve_source(settings["series"], source)[1] != location:
        raise ValueError("La fuente indicada difiere de la del workspace.")
    managed = {custom, location / "addons", location / "odoo/addons"}
    extra = tuple(Path(p) for p in result["addons_path"] if Path(p) not in managed)
    return custom, settings["series"], settings["source"], extra
