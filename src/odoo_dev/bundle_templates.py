"""Hardened deployment artifact renderers for Odoo Workbench release bundles.

Pure Python standard library. Never embeds secrets and never uses `sed` to
render configuration files. Uses Multi-stage Docker builds so build tools and
caches never enter the final runtime image.
"""
from __future__ import annotations

import re

DIGEST_RE = re.compile(r"@sha256:[0-9a-f]{64}$")


def repo_archive_subpath(repo: dict) -> str:
    """Return compact subpath under addons/ avoiding duplicate segments like custom/custom."""
    kind = repo["kind"]
    name = repo["name"]
    return kind if name == kind else f"{kind}/{name}"


def render_entrypoint_py() -> str:
    """Render a zero-sed Python runtime entrypoint with PBKDF2 admin_passwd and smart auto-upgrade."""
    return '''#!/usr/bin/env python3
"""Safe Odoo runtime configuration renderer & smart auto-upgrade entrypoint.

1. Reads non-secret runtime settings from environment variables and reads secrets
   exclusively from mounted secret files (/run/secrets/*).
2. Hashes admin_passwd to PBKDF2-SHA512 in memory so plaintext never reaches /tmp.
3. Writes an ephemeral 0600 config file inside tmpfs (compatible with read_only + noexec).
4. Optionally runs selective `odoo -u <changed_installed_modules>` using full-content
   SHA-256 addon hashes stored in PostgreSQL (ir_config_parameter) protected by
   pg_advisory_lock — no Git needed in production and catches code edits even when
   __manifest__.py version was not bumped.
5. Execs Odoo as PID 1 so SIGTERM shuts down workers cleanly.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

IDENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
HOST_RE = re.compile(r"^[A-Za-z0-9._:-]{1,253}$")
SSL_MODES = frozenset({"disable", "allow", "prefer", "require", "verify-ca", "verify-full"})
LOG_LEVELS = frozenset({
    "info", "debug_rpc", "warn", "test", "critical",
    "runbot", "debug_sql", "error", "debug", "debug_rpc_answer", "notset",
})
AUTO_UPGRADE_PARAM_KEY = "odoo_workbench.addon_hashes"
AUTO_UPGRADE_LOCK_ID = 79104219
HASHES_FILE = Path("/opt/odoo-addons/.addon-hashes.json")
MANUAL_SKIP_FLAGS = frozenset({
    "-i", "--init", "-u", "--update", "--stop-after-init", "--test-enable",
    "shell", "scaffold", "cloc", "deploy",
})


def _no_ctl(name: str, value: str) -> str:
    if "\\n" in value or "\\r" in value or "\\x00" in value:
        raise SystemExit(f"Valor inválido en {name}: contiene saltos de línea o caracteres de control.")
    return value


def _escape_ini(value: str) -> str:
    # Odoo uses Python configparser; literal '%' must be doubled to avoid interpolation errors.
    return value.replace("%", "%%")


def _ab64_encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii").replace("+", ".").rstrip("=")


def hash_admin_passwd(raw: str) -> str:
    """Hash master password to Odoo-compatible PBKDF2-SHA512 format."""
    if raw.startswith("$pbkdf2-sha512$"):
        return raw
    try:
        from passlib.context import CryptContext  # type: ignore[import-not-found]
        return CryptContext(["pbkdf2_sha512"]).hash(raw)
    except Exception:
        rounds = 60000
        salt = os.urandom(16)
        dk = hashlib.pbkdf2_hmac("sha512", raw.encode("utf-8"), salt, rounds)
        return f"$pbkdf2-sha512${rounds}${_ab64_encode(salt)}${_ab64_encode(dk)}"


def _read_secret(env_path_var: str, default_path: str, *, required: bool = True) -> str:
    target = Path(os.environ.get(env_path_var, default_path))
    if not target.is_file():
        if required:
            raise SystemExit(f"Falta el archivo de secreto requerido: {target}")
        return ""
    raw = target.read_text(encoding="utf-8").rstrip("\\r\\n")
    if required and not raw:
        raise SystemExit(f"El archivo de secreto está vacío: {target}")
    return _no_ctl(str(target), raw)


def _env_int(name: str, default: int, *, minimum: int = 0, maximum: int = 10**12) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        val = int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} debe ser un número entero (recibido: {raw!r}).") from exc
    if not minimum <= val <= maximum:
        raise SystemExit(f"{name} fuera de rango permitido ({minimum}..{maximum}): {val}.")
    return val


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "true" if default else "false").strip().lower()
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    raise SystemExit(f"{name} debe ser true/false (recibido: {raw!r}).")


def _env_ident(name: str, default: str, pattern: re.Pattern[str] = IDENT_RE) -> str:
    val = _no_ctl(name, os.environ.get(name, default).strip())
    if not val or not pattern.fullmatch(val):
        raise SystemExit(f"{name} tiene un formato inválido: {val!r}.")
    return val


def should_skip_auto_upgrade(args: list[str]) -> bool:
    for arg in args:
        if arg in MANUAL_SKIP_FLAGS or arg.startswith(("-i=", "--init=", "-u=", "--update=")):
            return True
    return False


def select_modules_to_upgrade(
    current_hashes: dict[str, str],
    saved_hashes: dict[str, str] | None,
    installed_modules: set[str],
    *,
    on_first_run: bool = False,
) -> list[str]:
    """Return sorted list of ALREADY INSTALLED modules whose full-content SHA-256 changed."""
    if saved_hashes is None:
        if not on_first_run:
            return []
        return sorted(mod for mod in installed_modules if mod in current_hashes)
    return sorted(
        mod
        for mod in installed_modules
        if mod in current_hashes and saved_hashes.get(mod) != current_hashes[mod]
    )


def _runtime_params() -> dict:
    db_host = _env_ident("ODOO_DB_HOST", "db", HOST_RE)
    db_port = _env_int("ODOO_DB_PORT", 5432, minimum=1, maximum=65535)
    db_user = _env_ident("ODOO_DB_USER", "odoo")
    db_name = _env_ident("ODOO_DB_NAME", "odoo_prod")
    dbfilter = _no_ctl("ODOO_DBFILTER", os.environ.get("ODOO_DBFILTER", f"^{db_name}$").strip())
    db_sslmode = os.environ.get("ODOO_DB_SSLMODE", "prefer").strip().lower()
    if db_sslmode not in SSL_MODES:
        raise SystemExit(f"ODOO_DB_SSLMODE inválido: {db_sslmode!r}.")
    addons_path = _no_ctl("ODOO_ADDONS_PATH", os.environ.get("ODOO_ADDONS_PATH", "/usr/lib/python3/dist-packages/odoo/addons").strip())
    data_dir = _no_ctl("ODOO_DATA_DIR", os.environ.get("ODOO_DATA_DIR", "/var/lib/odoo").strip())
    log_level = os.environ.get("ODOO_LOG_LEVEL", "info").strip().lower()
    if log_level not in LOG_LEVELS:
        raise SystemExit(f"ODOO_LOG_LEVEL inválido: {log_level!r}.")

    workers = _env_int("ODOO_WORKERS", 2, minimum=0, maximum=256)
    max_cron = _env_int("ODOO_MAX_CRON_THREADS", 1 if workers > 0 else 0, minimum=0, maximum=32)
    proxy_mode = _env_bool("ODOO_PROXY_MODE", True)
    list_db = _env_bool("ODOO_LIST_DB", False)
    http_port = _env_int("ODOO_INTERNAL_HTTP_PORT", 8069, minimum=1, maximum=65535)
    gevent_port = _env_int("ODOO_INTERNAL_GEVENT_PORT", 8072, minimum=1, maximum=65535)
    mem_soft = _env_int("ODOO_LIMIT_MEMORY_SOFT", 1610612736, minimum=134217728)
    mem_hard = _env_int("ODOO_LIMIT_MEMORY_HARD", 2013265920, minimum=mem_soft)
    time_cpu = _env_int("ODOO_LIMIT_TIME_CPU", 60, minimum=10, maximum=86400)
    time_real = _env_int("ODOO_LIMIT_TIME_REAL", 120, minimum=time_cpu, maximum=86400)
    db_maxconn = _env_int("ODOO_DB_MAXCONN", 16, minimum=4, maximum=256)
    pg_conn_budget = _env_int("ODOO_PG_MAX_CONNECTIONS_BUDGET", 100, minimum=20, maximum=10000)
    db_secret = _read_secret("ODOO_DB_PASSWORD_FILE", "/run/secrets/odoo_db", required=True)
    admin_secret = _read_secret("ODOO_ADMIN_PASSWD_FILE", "/run/secrets/odoo_admin_passwd", required=True)

    return {
        "db_host": db_host,
        "db_port": db_port,
        "db_user": db_user,
        "db_name": db_name,
        "db_sslmode": db_sslmode,
        "dbfilter": dbfilter,
        "addons_path": addons_path,
        "data_dir": data_dir,
        "log_level": log_level,
        "workers": workers,
        "max_cron": max_cron,
        "proxy_mode": proxy_mode,
        "list_db": list_db,
        "http_port": http_port,
        "gevent_port": gevent_port,
        "mem_soft": mem_soft,
        "mem_hard": mem_hard,
        "time_cpu": time_cpu,
        "time_real": time_real,
        "db_maxconn": db_maxconn,
        "pg_conn_budget": pg_conn_budget,
        "db_secret": db_secret,
        "admin_hash": hash_admin_passwd(admin_secret),
    }


def build_config(params: dict | None = None) -> str:
    p = params or _runtime_params()
    if p["list_db"]:
        sys.stderr.write("ADVERTENCIA: ODOO_LIST_DB=true expone el gestor de bases; usa false en producción.\\n")
    theoretical_conns = (p["workers"] + p["max_cron"] + 1) * p["db_maxconn"]
    if theoretical_conns > int(p["pg_conn_budget"] * 0.85):
        sys.stderr.write(
            f"ADVERTENCIA: techo de pools Odoo ({theoretical_conns} = ({p['workers']}+{p['max_cron']}+1)*{p['db_maxconn']}) "
            f"cerca o sobre el presupuesto de PostgreSQL ({p['pg_conn_budget']}). Revisa ODOO_DB_MAXCONN.\\n"
        )

    lines = [
        "[options]",
        f"admin_passwd = {_escape_ini(p['admin_hash'])}",
        f"addons_path = {_escape_ini(p['addons_path'])}",
        f"data_dir = {_escape_ini(p['data_dir'])}",
        f"db_host = {_escape_ini(p['db_host'])}",
        f"db_port = {p['db_port']}",
        f"db_user = {_escape_ini(p['db_user'])}",
        f"db_password = {_escape_ini(p['db_secret'])}",
        f"db_name = {_escape_ini(p['db_name'])}",
        f"db_sslmode = {p['db_sslmode']}",
        f"dbfilter = {_escape_ini(p['dbfilter'])}",
        f"list_db = {'True' if p['list_db'] else 'False'}",
        f"proxy_mode = {'True' if p['proxy_mode'] else 'False'}",
        f"http_port = {p['http_port']}",
        f"gevent_port = {p['gevent_port']}",
        f"workers = {p['workers']}",
        f"max_cron_threads = {p['max_cron']}",
        f"db_maxconn = {p['db_maxconn']}",
        f"limit_memory_soft = {p['mem_soft']}",
        f"limit_memory_hard = {p['mem_hard']}",
        f"limit_time_cpu = {p['time_cpu']}",
        f"limit_time_real = {p['time_real']}",
        f"log_level = {p['log_level']}",
    ]
    replica_host = _no_ctl("ODOO_DB_REPLICA_HOST", os.environ.get("ODOO_DB_REPLICA_HOST", "").strip())
    if replica_host:
        if not HOST_RE.fullmatch(replica_host):
            raise SystemExit(f"ODOO_DB_REPLICA_HOST inválido: {replica_host!r}.")
        replica_port = _env_int("ODOO_DB_REPLICA_PORT", p["db_port"], minimum=1, maximum=65535)
        lines.append(f"db_replica_host = {_escape_ini(replica_host)}")
        lines.append(f"db_replica_port = {replica_port}")
    return "\\n".join(lines) + "\\n"


def _connect_pg(p: dict):
    import psycopg2  # type: ignore[import-not-found]
    last_exc = None
    for _ in range(5):
        try:
            return psycopg2.connect(
                host=p["db_host"],
                port=p["db_port"],
                user=p["db_user"],
                password=p["db_secret"],
                dbname=p["db_name"],
                sslmode=p["db_sslmode"],
                connect_timeout=5,
            )
        except Exception as exc:
            last_exc = exc
            time.sleep(2)
    raise SystemExit(f"Auto-upgrade no pudo conectar a PostgreSQL: {last_exc}")


def run_auto_upgrade(conf_path: Path, p: dict, args: list[str]) -> None:
    if not _env_bool("ODOO_AUTO_UPGRADE", True):
        return
    if should_skip_auto_upgrade(args):
        return
    hashes_path = Path(os.environ.get("ODOO_ADDON_HASHES_FILE", str(HASHES_FILE)))
    if not hashes_path.is_file():
        return
    current_hashes = json.loads(hashes_path.read_text(encoding="utf-8"))
    if not isinstance(current_hashes, dict) or not current_hashes:
        return

    on_first_run = _env_bool("ODOO_AUTO_UPGRADE_ON_FIRST_RUN", False)
    conn = _connect_pg(p)
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(%s)", (AUTO_UPGRADE_LOCK_ID,))
            try:
                cur.execute(
                    "SELECT to_regclass('public.ir_module_module'), to_regclass('public.ir_config_parameter')"
                )
                mod_tbl, cfg_tbl = cur.fetchone()
                if not mod_tbl or not cfg_tbl:
                    conn.rollback()
                    return

                cur.execute(
                    "SELECT name FROM ir_module_module WHERE state IN ('installed', 'to upgrade')"
                )
                installed = {row[0] for row in cur.fetchall()}

                cur.execute(
                    "SELECT value FROM ir_config_parameter WHERE key = %s",
                    (AUTO_UPGRADE_PARAM_KEY,),
                )
                row = cur.fetchone()
                saved_hashes = json.loads(row[0]) if row and row[0] else None

                to_upgrade = select_modules_to_upgrade(
                    current_hashes, saved_hashes, installed, on_first_run=on_first_run
                )
                if to_upgrade:
                    mod_csv = ",".join(to_upgrade)
                    sys.stderr.write(
                        f"[odoo-entrypoint] Auto-upgrade detectado para módulos instalados modificados: {mod_csv}\\n"
                    )
                    sys.stderr.flush()
                    proc = subprocess.run(
                        [
                            "odoo", "-c", str(conf_path),
                            "-d", p["db_name"],
                            "-u", mod_csv,
                            "--stop-after-init", "--no-http",
                        ],
                        check=False,
                    )
                    if proc.returncode != 0:
                        conn.rollback()
                        raise SystemExit(
                            f"[odoo-entrypoint] Auto-upgrade falló (exit={proc.returncode}) para: {mod_csv}"
                        )

                merged = {**(saved_hashes or {}), **current_hashes}
                payload = json.dumps(merged, sort_keys=True)
                if row is None:
                    cur.execute(
                        "INSERT INTO ir_config_parameter (key, value, create_uid, write_uid, create_date, write_date) "
                        "VALUES (%s, %s, 1, 1, NOW(), NOW())",
                        (AUTO_UPGRADE_PARAM_KEY, payload),
                    )
                else:
                    cur.execute(
                        "UPDATE ir_config_parameter SET value = %s, write_uid = 1, write_date = NOW() WHERE key = %s",
                        (payload, AUTO_UPGRADE_PARAM_KEY),
                    )
                conn.commit()
            finally:
                try:
                    cur.execute("SELECT pg_advisory_unlock(%s)", (AUTO_UPGRADE_LOCK_ID,))
                    conn.commit()
                except Exception:
                    pass
    finally:
        conn.close()


def main() -> None:
    tmp_dir = Path(os.environ.get("TMPDIR", "/tmp"))
    conf_path = tmp_dir / "odoo-runtime.conf"
    params = _runtime_params()
    content = build_config(params)
    fd = os.open(conf_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, content.encode("utf-8"))
    finally:
        os.close(fd)
    args = sys.argv[1:]
    if args and args[0] == "odoo":
        args = args[1:]
    run_auto_upgrade(conf_path, params, args)
    os.execvp("odoo", ["odoo", "-c", str(conf_path), *args])


if __name__ == "__main__":
    main()
'''


def render_dockerfile(
    slug: str,
    series: str,
    base_image: str,
    repos: list[dict],
    *,
    has_requirements: bool,
    profile: str,
) -> str:
    """Render a hardened Multi-stage Dockerfile (deps-builder -> addons-stage -> runtime)."""
    copy_lines = []
    enterprise_paths: list[str] = []
    extra_paths: list[str] = []
    for repo in repos:
        subpath = repo_archive_subpath(repo)
        dest = f"/opt/odoo-addons/{subpath}"
        copy_lines.append(f"COPY ./addons/{subpath}/ {dest}/")
        if repo["kind"] == "enterprise":
            enterprise_paths.append(dest)
        else:
            extra_paths.append(dest)
    copy_lines.append("COPY ./addons/.addon-hashes.json /opt/odoo-addons/.addon-hashes.json")
    addons_paths = [*enterprise_paths, "/usr/lib/python3/dist-packages/odoo/addons", *extra_paths]
    addons_csv = ",".join(addons_paths)
    copies = "\n".join(copy_lines) if copy_lines else "# Sin repositorios adicionales declarados."

    digest_note = (
        "# Imagen base fijada por digest inmutable."
        if DIGEST_RE.search(base_image)
        else "# ADVERTENCIA: fija esta imagen base por @sha256:... antes de producción estricta."
    )

    deps_stage = ""
    deps_copy = ""
    env_block = f'ENV ODOO_ADDONS_PATH="{addons_csv}"'
    if has_requirements:
        deps_stage = f"""# ── Etapa 1: Construcción aislada de dependencias Python (nunca llegan compiladores ni caché a producción)
FROM {base_image} AS deps-builder
USER root
# Si algún paquete en requirements.txt requiere compilar extensiones C nativas, instala aquí
# build-essential / libpq-dev con `apt-get install --no-install-recommends`; jamás pasarán a la etapa runtime.
# Con BuildKit también puedes usar `--mount=type=secret,id=pip_conf` para índices privados sin dejar trazas.
COPY ./requirements.txt /tmp/requirements.txt
RUN mkdir -p /opt/odoo-deps \\
    && python3 -m pip install --no-cache-dir --target /opt/odoo-deps -r /tmp/requirements.txt \\
    && find /opt/odoo-deps -type d -name __pycache__ -exec rm -rf {{}} + \\
    && chmod -R a-w /opt/odoo-deps \\
    && rm -f /tmp/requirements.txt

"""
        deps_copy = "COPY --from=deps-builder --chown=odoo:odoo /opt/odoo-deps /opt/odoo-deps\n"
        env_block = f'ENV PYTHONPATH="/opt/odoo-deps" \\\n    ODOO_ADDONS_PATH="{addons_csv}"'

    return f"""# syntax=docker/dockerfile:1
# Dockerfile Multi-stage endurecido generado por Odoo Workbench (Odoo {series} · perfil {profile}).
# Seguridad máxima (OWASP / CIS):
#   - Construcción por etapas: dependencias y normalización de addons aisladas de la imagen final `runtime`.
#   - Addons inmutables en /opt/odoo-addons (evita el VOLUME /mnt/extra-addons de la imagen oficial que oculta código nuevo en redeploys).
#   - Cero secretos en capas: variables operativas en runtime desde .env.production y contraseñas desde /run/secrets/*.
#   - Cero `sed`: configuración validada por /usr/local/bin/odoo-entrypoint.py con admin_passwd en PBKDF2-SHA512.
#   - Auto-upgrade selectivo: huellas SHA-256 por módulo en /opt/odoo-addons/.addon-hashes.json (sin Git en prod).
{digest_note}

{deps_stage}# ── Etapa {'2' if has_requirements else '1'}: Empaquetado limpio de addons en solo lectura
FROM {base_image} AS addons-stage
USER root
{copies}
RUN mkdir -p /opt/odoo-addons \\
    && find /opt/odoo-addons -type d -name __pycache__ -exec rm -rf {{}} + \\
    && chmod -R a-w /opt/odoo-addons

# ── Etapa final: Runtime mínimo e inmutable (USER odoo, sin compiladores ni herramientas de build)
FROM {base_image} AS runtime

LABEL org.opencontainers.image.title="{slug}-odoo" \\
      org.opencontainers.image.description="Odoo {series} hardened multi-stage production image ({profile})" \\
      org.opencontainers.image.version="{series}"

USER root
COPY ./docker/entrypoint.py /usr/local/bin/odoo-entrypoint.py
RUN chmod 0555 /usr/local/bin/odoo-entrypoint.py
{deps_copy}COPY --from=addons-stage --chown=odoo:odoo /opt/odoo-addons /opt/odoo-addons

USER odoo
{env_block}
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \\
    CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8069/web/health', timeout=3)"]
ENTRYPOINT ["python3", "/usr/local/bin/odoo-entrypoint.py"]
CMD []
"""


def render_dockerignore() -> str:
    return """# Garantiza que secretos, .env, CI, K8s y datos operativos nunca entren en la imagen Docker.
.env
.env.*
.secrets
.secrets/
backups
backups/
ci
ci/
k8s
k8s/
etc
etc/
*.tar.gz
*.dump
*.sql
*.log
compose.prod.yaml
deploy.sh
README-DEPLOY.md
RELEASE-MANIFEST.json
SHA256SUMS
"""


def render_env_template(
    slug: str,
    series: str,
    pg_image: str,
    sizing_plan: dict,
    *,
    overrides: dict | None = None,
) -> str:
    major = series.split(".")[0]
    ov = overrides or {}
    db_name = ov.get("db_name") or f"{slug}_{major}_prod"
    profile = sizing_plan["profile"]
    include_db = sizing_plan["include_db"]
    o = sizing_plan["odoo"]
    p = sizing_plan["postgresql"]

    db_host_default = ov.get("db_host") or ("db" if include_db else "REPLACE_WITH_PRIVATE_PG_HOST")
    http_port = int(ov.get("http_port") or 8069)
    gevent_port = int(ov.get("gevent_port") or (http_port + 3 if http_port != 8069 else 8072))

    pg_img_line = f"POSTGRES_IMAGE={pg_image}\n" if include_db else ""
    pg_runtime_block = ""
    if include_db:
        pg_runtime_block = f"""
# Recursos y tuning PostgreSQL 17 (modificables en cada redeploy con `./deploy.sh redeploy`)
PG_MEM_LIMIT={p['mem_limit']}
PG_CPUS={p['cpus']}
PG_PIDS_LIMIT={p['pids_limit']}
PG_SHM_SIZE={p['shm_size']}
PG_SHARED_BUFFERS={p['shared_buffers']}
PG_WORK_MEM={p['work_mem']}
PG_EFFECTIVE_CACHE_SIZE={p['effective_cache_size']}
PG_MAINTENANCE_WORK_MEM={p['maintenance_work_mem']}
PG_MAX_CONNECTIONS={p['max_connections']}
PG_MAX_WAL_SIZE={p['max_wal_size']}
"""
    replica_note = (
        "\n# Opcional (Odoo 18/19 alto volumen sin ClickHouse): réplica de solo lectura para reportes\n"
        "# ODOO_DB_REPLICA_HOST=pg-replica.internal\n"
        "# ODOO_DB_REPLICA_PORT=5432\n"
        if profile == "bigdata"
        else ""
    )
    return f"""# Variables operativas NO SECRETAS para producción · {slug} (Odoo {series} · perfil: {profile})
# Copia este archivo como `.env.production` junto a `compose.prod.yaml`.
# Para cambiar cualquier parámetro en un redeploy: edita `.env.production` y ejecuta `./deploy.sh redeploy`
# (sin editar compose.prod.yaml ni reconstruir la imagen Docker).
# NUNCA guardes contraseñas ni API keys aquí: las credenciales viven en `.secrets/` (modo 0700).
# Presupuesto calculado (candidato inicial para validar en staging):
#   Host base: {sizing_plan['host']['cpus']} vCPU / {sizing_plan['host']['ram_gb']} GiB RAM
#   Odoo cgroup: {o['cpus']} vCPU / {o['mem_limit']} · PG ref: {p['ram_mib']} MiB ({p['shared_buffers']} shared_buffers)

COMPOSE_PROJECT_NAME={slug}_{major}_prod

# Imagen construida con `./deploy.sh build` (o fijada por digest `@sha256:...` desde tu registry CI).
ODOO_RELEASE_IMAGE={slug}-odoo:{series}
{pg_img_line}ODOO_PLATFORM=linux/amd64

# Base de datos ({'contenedor privado en Compose' if include_db else 'PostgreSQL externo/gestionado en red privada'})
ODOO_DB_HOST={db_host_default}
ODOO_DB_PORT=5432
ODOO_DB_USER=odoo
ODOO_DB_NAME={db_name}
ODOO_DB_SSLMODE={o['db_sslmode']}
ODOO_DBFILTER=^{db_name}$
ODOO_PG_MAX_CONNECTIONS_BUDGET={p['max_connections']}

# Puertos publicados SOLO en loopback (coloca Nginx / Caddy / Traefik / Coolify TLS delante)
ODOO_HTTP_PORT={http_port}
ODOO_GEVENT_PORT={gevent_port}

# Recursos del contenedor Odoo (modificables en cada redeploy sin tocar compose.prod.yaml)
ODOO_MEM_LIMIT={o['mem_limit']}
ODOO_CPUS={o['cpus']}
ODOO_PIDS_LIMIT={o['pids_limit']}

# Dimensionamiento inicial de odoo.conf calculado con infrastructure_baseline
ODOO_PROXY_MODE=true
ODOO_LIST_DB=false
ODOO_WORKERS={o['workers']}
ODOO_MAX_CRON_THREADS={o['max_cron_threads']}
ODOO_DB_MAXCONN={o['db_maxconn']}
ODOO_LIMIT_MEMORY_SOFT={o['limit_memory_soft']}
ODOO_LIMIT_MEMORY_HARD={o['limit_memory_hard']}
ODOO_LIMIT_TIME_CPU={o['limit_time_cpu']}
ODOO_LIMIT_TIME_REAL={o['limit_time_real']}
ODOO_LOG_LEVEL=info

# Auto-upgrade selectivo dentro del contenedor (sin Git en prod, detecta cambios en código por SHA-256)
ODOO_AUTO_UPGRADE=true
ODOO_AUTO_UPGRADE_ON_FIRST_RUN=false{pg_runtime_block}{replica_note}
"""


def render_compose_prod(
    slug: str,
    series: str,
    pg_image: str,
    sizing_plan: dict,
    *,
    overrides: dict | None = None,
) -> str:
    major = series.split(".")[0]
    ov = overrides or {}
    default_db = ov.get("db_name") or f"{slug}_{major}_prod"
    default_img = f"{slug}-odoo:{series}"
    default_host = ov.get("db_host") or ("db" if sizing_plan["include_db"] else "postgres.internal")
    default_http = int(ov.get("http_port") or 8069)
    default_gevent = int(ov.get("gevent_port") or (default_http + 3 if default_http != 8069 else 8072))
    profile = sizing_plan["profile"]
    include_db = sizing_plan["include_db"]
    o = sizing_plan["odoo"]
    p = sizing_plan["postgresql"]

    db_service = ""
    db_depends = ""
    db_volumes = ""
    db_sec_block = ""
    db_config = ""

    if include_db:
        pg_cmd_args = [
            "postgres",
            "-c", f"shared_buffers=${{PG_SHARED_BUFFERS:-{p['shared_buffers']}}}",
            "-c", f"work_mem=${{PG_WORK_MEM:-{p['work_mem']}}}",
            "-c", f"effective_cache_size=${{PG_EFFECTIVE_CACHE_SIZE:-{p['effective_cache_size']}}}",
            "-c", f"maintenance_work_mem=${{PG_MAINTENANCE_WORK_MEM:-{p['maintenance_work_mem']}}}",
            "-c", f"max_connections=${{PG_MAX_CONNECTIONS:-{p['max_connections']}}}",
            "-c", f"max_wal_size=${{PG_MAX_WAL_SIZE:-{p['max_wal_size']}}}",
            "-c", "checkpoint_completion_target=0.9",
            "-c", "random_page_cost=1.1",
            "-c", "log_min_duration_statement=1000",
        ]
        pg_cmd_yaml = ", ".join(f'"{a}"' for a in pg_cmd_args)
        db_service = f"""  db:
    image: ${{POSTGRES_IMAGE:-{pg_image}}}
    platform: ${{ODOO_PLATFORM:-linux/amd64}}
    restart: unless-stopped
    mem_limit: ${{PG_MEM_LIMIT:-{p['mem_limit']}}}
    cpus: ${{PG_CPUS:-{p['cpus']}}}
    pids_limit: ${{PG_PIDS_LIMIT:-{p['pids_limit']}}}
    shm_size: ${{PG_SHM_SIZE:-{p['shm_size']}}}
    networks:
      - odoo_internal
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_admin
    command: [{pg_cmd_yaml}]
    secrets:
      - pg_admin
      - odoo_db
    security_opt:
      - "no-new-privileges:true"
    configs:
      - source: init_roles
        target: /docker-entrypoint-initdb.d/10-odoo.sql
    volumes:
      - postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "odoo", "-d", "${{ODOO_DB_NAME:-{default_db}}}"]
      interval: 5s
      timeout: 3s
      retries: 30

"""
        db_depends = """    depends_on:
      db:
        condition: service_healthy
"""
        db_volumes = "  postgres-data:\n"
        db_sec_block = """  pg_admin:
    file: ./.secrets/pg_admin
"""
        db_config = f"""
configs:
  init_roles:
    content: |
      \\set app_password `cat /run/secrets/odoo_db`
      CREATE ROLE odoo LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
      CREATE DATABASE ${{ODOO_DB_NAME:-{default_db}}} OWNER odoo;
"""

    return f"""# Compose de producción endurecido generado por Odoo Workbench · {slug} (Odoo {series} · perfil: {profile}).
# - Todo parámetro operativo viene de `.env.production` (cambia valores y ejecuta `./deploy.sh redeploy`).
# - Sin bind mounts de código (addons inmutables dentro de la imagen Multi-stage).
# - Sin contraseñas en `environment:` (secretos exclusivamente en `/run/secrets/*`).
# - Configuración renderizada en runtime por Python en tmpfs (sin `sed`, rootfs read-only).
# - Compatible con `odoo-workbench audit-compose` una vez fijados los digests `@sha256:...`.
services:
{db_service}  odoo:
    image: ${{ODOO_RELEASE_IMAGE:-{default_img}}}
    platform: ${{ODOO_PLATFORM:-linux/amd64}}
    restart: unless-stopped
    user: odoo
    mem_limit: ${{ODOO_MEM_LIMIT:-{o['mem_limit']}}}
    cpus: ${{ODOO_CPUS:-{o['cpus']}}}
    pids_limit: ${{ODOO_PIDS_LIMIT:-{o['pids_limit']}}}
    networks:
      - odoo_internal
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=64m
    secrets:
      - odoo_db
      - odoo_admin_passwd
{db_depends}    environment:
      ODOO_DB_HOST: ${{ODOO_DB_HOST:-{default_host}}}
      ODOO_DB_PORT: ${{ODOO_DB_PORT:-5432}}
      ODOO_DB_USER: ${{ODOO_DB_USER:-odoo}}
      ODOO_DB_NAME: ${{ODOO_DB_NAME:-{default_db}}}
      ODOO_DB_SSLMODE: ${{ODOO_DB_SSLMODE:-{o['db_sslmode']}}}
      ODOO_DBFILTER: ${{ODOO_DBFILTER:-^{default_db}$$}}
      ODOO_PG_MAX_CONNECTIONS_BUDGET: ${{ODOO_PG_MAX_CONNECTIONS_BUDGET:-{p['max_connections']}}}
      ODOO_PROXY_MODE: ${{ODOO_PROXY_MODE:-true}}
      ODOO_LIST_DB: ${{ODOO_LIST_DB:-false}}
      ODOO_WORKERS: ${{ODOO_WORKERS:-{o['workers']}}}
      ODOO_MAX_CRON_THREADS: ${{ODOO_MAX_CRON_THREADS:-{o['max_cron_threads']}}}
      ODOO_DB_MAXCONN: ${{ODOO_DB_MAXCONN:-{o['db_maxconn']}}}
      ODOO_LIMIT_MEMORY_SOFT: ${{ODOO_LIMIT_MEMORY_SOFT:-{o['limit_memory_soft']}}}
      ODOO_LIMIT_MEMORY_HARD: ${{ODOO_LIMIT_MEMORY_HARD:-{o['limit_memory_hard']}}}
      ODOO_LIMIT_TIME_CPU: ${{ODOO_LIMIT_TIME_CPU:-{o['limit_time_cpu']}}}
      ODOO_LIMIT_TIME_REAL: ${{ODOO_LIMIT_TIME_REAL:-{o['limit_time_real']}}}
      ODOO_LOG_LEVEL: ${{ODOO_LOG_LEVEL:-info}}
      ODOO_AUTO_UPGRADE: ${{ODOO_AUTO_UPGRADE:-true}}
      ODOO_AUTO_UPGRADE_ON_FIRST_RUN: ${{ODOO_AUTO_UPGRADE_ON_FIRST_RUN:-false}}
    ports:
      - "127.0.0.1:${{ODOO_HTTP_PORT:-{default_http}}}:8069"
      - "127.0.0.1:${{ODOO_GEVENT_PORT:-{default_gevent}}}:8072"
    volumes:
      - odoo-data:/var/lib/odoo
    healthcheck:
      test: ["CMD", "python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8069/web/health', timeout=3)"]
      interval: 30s
      timeout: 5s
      start_period: 60s
      retries: 3

networks:
  odoo_internal:
    driver: bridge

volumes:
{db_volumes}  odoo-data:

secrets:
{db_sec_block}  odoo_db:
    file: ./.secrets/odoo_db
  odoo_admin_passwd:
    file: ./.secrets/odoo_admin_passwd
{db_config}"""


def render_pg_tuning_conf(slug: str, sizing_plan: dict) -> str:
    p = sizing_plan["postgresql"]
    o = sizing_plan["odoo"]
    profile = sizing_plan["profile"]
    bigdata_extra = ""
    if profile == "bigdata":
        bigdata_extra = """
# Ajustes orientativos para alto volumen transaccional/reportes en PostgreSQL (SIN requerir ClickHouse)
autovacuum_max_workers = 4
autovacuum_naptime = 30s
autovacuum_vacuum_cost_limit = 1000
track_io_timing = on
shared_preload_libraries = 'pg_stat_statements'
# Nota: si en el futuro separan analítica histórica masiva (BI multi-año), pueden evaluar
# una réplica de solo lectura (ODOO_DB_REPLICA_HOST) o un motor OLAP aparte como opción posterior.
"""
    return f"""# Parámetros PostgreSQL 17 orientativos · {slug} (perfil: {profile})
# Calculado con Odoo Workbench `infrastructure_baseline` para {p['ram_mib']} MiB RAM efectiva.
# Tratar como hipótesis inicial para medir en staging (pg_stat_statements, WAL, temporales, locks).
# Techo de pools Odoo configurado: ({o['workers']} workers + {o['max_cron_threads']} cron + 1) * {o['db_maxconn']} <= {p['max_connections']}

shared_buffers = {p['shared_buffers']}
effective_cache_size = {p['effective_cache_size']}
work_mem = {p['work_mem']}
maintenance_work_mem = {p['maintenance_work_mem']}
max_connections = {p['max_connections']}
max_wal_size = {p['max_wal_size']}
checkpoint_completion_target = 0.9
random_page_cost = 1.1
log_min_duration_statement = 1000
{bigdata_extra}"""


def render_deploy_sh(series: str, sizing_plan: dict) -> str:
    no_demo = "" if series == "19.0" else " --without-demo=all"
    include_db = sizing_plan["include_db"]
    sec_list = "pg_admin odoo_db odoo_admin_passwd" if include_db else "odoo_db odoo_admin_passwd"
    wait_db_cmd = 'docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d --wait db\n        ' if include_db else ""

    if include_db:
        backup_db_block = """        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T db \\
            pg_dump -U "${ODOO_DB_USER:-odoo}" -Fc "${ODOO_DB_NAME}" > "$out/db.dump" """
        restore_check_block = """        test_db="${ODOO_DB_NAME}_restore_check"
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T db \\
            psql -U postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS \\"${test_db}\\";" -c "CREATE DATABASE \\"${test_db}\\" OWNER \\"${ODOO_DB_USER:-odoo}\\";"
        status=0
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T db \\
            pg_restore -U "${ODOO_DB_USER:-odoo}" -d "$test_db" --no-owner --role="${ODOO_DB_USER:-odoo}" < "$src/db.dump" || status=$?
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" exec -T db \\
            psql -U postgres -c "DROP DATABASE IF EXISTS \\"${test_db}\\";" >/dev/null 2>&1 || true
        if [ "$status" -ne 0 ]; then
            echo "Fallo al ensayar restauración de $src/db.dump." >&2
            exit "$status"
        fi
        echo "Ensayo de restauración PostgreSQL OK (base temporal eliminada)." """
    else:
        backup_db_block = """        pgpass_tmp=$(mktemp)
        chmod 0600 "$pgpass_tmp"
        trap 'rm -f "$pgpass_tmp"' EXIT
        printf '%s:%s:%s:%s:%s\\n' "${ODOO_DB_HOST}" "${ODOO_DB_PORT:-5432}" "${ODOO_DB_NAME}" "${ODOO_DB_USER:-odoo}" "$(cat "$ROOT/.secrets/odoo_db")" > "$pgpass_tmp"
        PGPASSFILE="$pgpass_tmp" PGSSLMODE="${ODOO_DB_SSLMODE:-require}" \\
            pg_dump -h "${ODOO_DB_HOST}" -p "${ODOO_DB_PORT:-5432}" -U "${ODOO_DB_USER:-odoo}" -Fc "${ODOO_DB_NAME}" > "$out/db.dump"
        rm -f "$pgpass_tmp" """
        restore_check_block = """        pg_restore --list "$src/db.dump" >/dev/null
        echo "Índice de respaldo db.dump legible OK. Para prueba completa en BD externa, restaura en tu instancia staging aislada." """

    return f"""#!/bin/sh
set -eu

cd "$(dirname "$0")"
ROOT=$(pwd -P)
ENV_FILE="$ROOT/.env.production"
COMPOSE_FILE="$ROOT/compose.prod.yaml"

load_env() {{
    if [ ! -f "$ENV_FILE" ]; then
        echo "Falta $ENV_FILE. Copia .env.production.example a .env.production y revísalo." >&2
        exit 1
    fi
    # Lee pares clave=valor sin ejecutar código de shell arbitrario.
    while IFS= read -r line || [ -n "$line" ]; do
        case "$line" in
            ''|'#'*) continue ;;
            *=*)
                key=${{line%%=*}}
                val=${{line#*=}}
                case "$key" in
                    *[!A-Za-z0-9_]*|'') continue ;;
                esac
                export "$key=$val"
                ;;
        esac
    done < "$ENV_FILE"
}}

validate_config() {{
    load_env
    case "${{ODOO_DB_NAME:-}}" in
        ''|*[!a-z0-9_]*)
            echo "ODOO_DB_NAME inválido en .env.production (usa solo minúsculas, números y guion bajo)." >&2
            exit 1
            ;;
    esac
    case "${{ODOO_DB_HOST:-}}" in
        ''|'REPLACE_WITH_'*)
            echo "Define ODOO_DB_HOST real en .env.production antes de continuar." >&2
            exit 1
            ;;
    esac
    for sec in {sec_list}; do
        if [ ! -s "$ROOT/.secrets/$sec" ]; then
            echo "Falta secreto .secrets/$sec. Ejecuta: ./deploy.sh init-secrets" >&2
            exit 1
        fi
    done
}}

gen_secret() {{
    if command -v openssl >/dev/null 2>&1; then
        openssl rand -hex 24
    else
        python3 -c "import secrets; print(secrets.token_hex(24))"
    fi
}}

cmd="${{1:-help}}"
case "$cmd" in
    init-secrets)
        mkdir -p "$ROOT/.secrets"
        chmod 0700 "$ROOT/.secrets"
        for sec in {sec_list}; do
            target="$ROOT/.secrets/$sec"
            if [ -s "$target" ]; then
                echo "Conservando secreto existente: .secrets/$sec"
            else
                umask 077
                gen_secret > "$target"
                chmod 0444 "$target"
                echo "Creado secreto: .secrets/$sec"
            fi
        done
        ;;
    check)
        validate_config
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" config -q
        echo "Configuración y secretos válidos (sin secretos dentro de la imagen)."
        ;;
    audit)
        validate_config
        if ! command -v odoo-workbench >/dev/null 2>&1 && ! command -v odoo-dev >/dev/null 2>&1; then
            echo "Instala odoo-workbench en tu runner para ejecutar audit-compose." >&2
            exit 1
        fi
        tool=$(command -v odoo-workbench || command -v odoo-dev)
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" config --format json | \\
            "$tool" audit-compose --image "${{ODOO_RELEASE_IMAGE:?Define ODOO_RELEASE_IMAGE con @sha256:...}}" \\
                --odoo-service odoo --platform "${{ODOO_PLATFORM:-linux/amd64}}"
        ;;
    build)
        load_env
        image="${{ODOO_RELEASE_IMAGE:?Define ODOO_RELEASE_IMAGE en .env.production}}"
        pull_flag=""
        if [ "${{2:-}}" = "--pull" ]; then
            pull_flag="--pull"
        fi
        if [ -n "${{ODOO_PLATFORM:-}}" ]; then
            docker build $pull_flag --platform "$ODOO_PLATFORM" -t "$image" "$ROOT"
        else
            docker build $pull_flag -t "$image" "$ROOT"
        fi
        echo "Imagen Multi-stage limpia construida: $image"
        ;;
    init)
        validate_config
        {wait_db_cmd}docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" run --rm --no-deps odoo \\
            -i base{no_demo} --stop-after-init --no-http
        echo "Base inicializada correctamente: $ODOO_DB_NAME"
        ;;
    up)
        validate_config
        {wait_db_cmd}docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d odoo
        echo "Odoo activo en 127.0.0.1:${{ODOO_HTTP_PORT:-8069}} (detrás de tu proxy TLS)."
        ;;
    redeploy)
        validate_config
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" config -q
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d --force-recreate --no-build
        echo "Redeploy aplicado con los nuevos valores de .env.production (sin reconstruir imagen)."
        ;;
    stop)
        load_env
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" stop
        ;;
    logs)
        load_env
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" logs -f odoo
        ;;
    upgrade)
        validate_config
        modules="${{2:-}}"
        case "$modules" in
            ''|*[!a-z0-9_,]*)
                echo "Usa: ./deploy.sh upgrade modulo_a,modulo_b" >&2
                exit 2
                ;;
        esac
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" stop odoo
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" run --rm --no-deps odoo \\
            -u "$modules" --stop-after-init --no-http
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" up -d odoo
        ;;
    backup)
        validate_config
        stamp=$(date -u +%Y%m%dT%H%M%SZ)
        out="$ROOT/backups/$stamp"
        mkdir -p "$out"
        chmod 0700 "$out"
{backup_db_block}
        docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" run --rm --no-deps --entrypoint tar odoo \\
            -czf - -C /var/lib/odoo filestore > "$out/filestore.tar.gz"
        (cd "$out" && sha256sum db.dump filestore.tar.gz > SHA256SUMS 2>/dev/null || shasum -a 256 db.dump filestore.tar.gz > SHA256SUMS)
        echo "Respaldo coordinado listo en: $out"
        ;;
    restore-check)
        validate_config
        src="${{2:-}}"
        if [ -z "$src" ] || [ ! -f "$src/db.dump" ] || [ ! -f "$src/SHA256SUMS" ]; then
            echo "Usa: ./deploy.sh restore-check ./backups/<TIMESTAMP>" >&2
            exit 2
        fi
        (cd "$src" && (sha256sum -c SHA256SUMS 2>/dev/null || shasum -a 256 -c SHA256SUMS))
        tar -tzf "$src/filestore.tar.gz" >/dev/null
{restore_check_block}
        ;;
    *)
        echo "Uso: ./deploy.sh [init-secrets|check|audit|build|init|up|redeploy|upgrade MODULOS|backup|restore-check RUTA|stop|logs]" >&2
        exit 2
        ;;
esac
"""


def render_audit_release_sh() -> str:
    """Hardened Compose + Trivy remote digest audit script from odoo_linting_cicd."""
    return """#!/usr/bin/env bash
# Input: docker compose config --format json. Never print the rendered configuration.
# Run on a trusted CI runner using a read-only registry identity, without Docker socket.
set -euo pipefail
umask 077
tool=$(command -v odoo-workbench || command -v odoo-dev)
report=$("$tool" audit-compose "$@") || {
  printf '%s\\n' "$report" >&2
  exit 1
}
platform=$(jq -er 'select(.ok == true) | .platform' <<< "$report")
images=$(jq -er '.images[]' <<< "$report")
test -n "$images"

temp=$(mktemp -d)
temp=$(cd "$temp" && pwd)
trap 'rm -f "$temp/scan.json"; rmdir "$temp"' EXIT
cd "$temp"
trivy image --disable-telemetry --download-db-only --no-progress
trivy version --format json | jq -e '
  .VulnerabilityDB.NextUpdate | sub("\\\\.[0-9]+Z$";"Z") | fromdateiso8601 > now
' >/dev/null
while IFS= read -r image; do
  printf 'Audit %s (%s)\\n' "$image" "$platform"
  : > scan.json
  trivy image --disable-telemetry --image-src remote --platform "$platform" --no-progress \\
    --scanners vuln,secret --ignorefile /dev/null --secret-config '' --exit-on-eol 1 \\
    --list-all-pkgs --format json --output scan.json "$image"
  jq -e '
    {inventory: any(.Results[]; .Class == "os-pkgs" and (.Packages | length > 0)),
     secrets: [.Results[].Secrets[]?] | length,
     blocking: [.Results[].Vulnerabilities[]?
       | select(.Severity == "HIGH" or .Severity == "CRITICAL")
       | {VulnerabilityID, PkgName, InstalledVersion, FixedVersion, Severity}]}
    | ., (.inventory and .secrets == 0 and (.blocking | length == 0))
  ' scan.json
done <<< "$images"
"""


def render_ci_github_workflow(slug: str, series: str) -> str:
    major = series.split(".")[0]
    return f"""# Pipeline CI/CD en 4 etapas generado por Odoo Workbench · {slug} (Odoo {series}).
# Fija las acciones de terceros por SHA completo antes de activar en producción.
name: Odoo Release Pipeline ({slug})

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  static-and-security:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install Odoo Workbench CLI
        run: pip install odoo-dev-toolkit
      - name: Validate addons and strict security scan
        run: |
          odoo-workbench review ./addons -v {major} --json
          odoo-workbench security ./addons -v {major} --strict --json

  build-and-audit:
    needs: static-and-security
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Audit rendered Compose and remote image digest with Trivy
        env:
          ODOO_IMAGE: ${{{{ vars.CANDIDATE_IMAGE_DIGEST }}}}
          TARGET_PLATFORM: linux/amd64
        run: |
          docker compose --env-file .env.production.example -f compose.prod.yaml config --format json | \\
            bash ./ci/audit-release.sh --odoo-service odoo --image "$ODOO_IMAGE" --platform "$TARGET_PLATFORM"

  promote-production:
    needs: [static-and-security, build-and-audit]
    if: github.event_name == 'workflow_dispatch'
    runs-on: ubuntu-24.04
    environment: production
    steps:
      - name: Manual protected promotion checkpoint
        run: echo "Promover exclusivamente el digest auditado tras verificar respaldo y ventana de cambio."
"""


def render_ci_gitlab(slug: str, series: str) -> str:
    major = series.split(".")[0]
    return f"""# Pipeline GitLab CI de referencia generado por Odoo Workbench · {slug} (Odoo {series}).
stages:
  - lint_security
  - security_audit
  - deploy

static_and_security:
  stage: lint_security
  image: python:3.12-slim
  allow_failure: false
  script:
    - pip install --no-cache-dir odoo-dev-toolkit
    - odoo-workbench review ./addons -v {major} --json
    - odoo-workbench security ./addons -v {major} --strict --json

docker_audit:
  stage: security_audit
  needs: [static_and_security]
  allow_failure: false
  script:
    - docker compose --env-file .env.production.example -f compose.prod.yaml config --format json | bash ./ci/audit-release.sh --odoo-service odoo --image "$CANDIDATE_IMAGE_DIGEST" --platform linux/amd64

deploy_production:
  stage: deploy
  needs: [static_and_security, docker_audit]
  when: manual
  environment:
    name: production
  script:
    - echo "Desplegar únicamente el digest auditado con evidencia de respaldo y restauración."
"""


def render_k8s_manifests(
    slug: str,
    series: str,
    sizing_plan: dict,
    *,
    overrides: dict | None = None,
) -> dict[str, str]:
    k8s_name = slug.replace("_", "-")
    major = series.split(".")[0]
    ov = overrides or {}
    db_name = ov.get("db_name") or f"{slug}_{major}_prod"
    db_host = ov.get("db_host") or "postgres.internal"
    o = sizing_plan["odoo"]
    p = sizing_plan["postgresql"]

    configmap = f"""apiVersion: v1
kind: ConfigMap
metadata:
  name: {k8s_name}-odoo-config
data:
  ODOO_DB_HOST: "{db_host}"
  ODOO_DB_PORT: "5432"
  ODOO_DB_USER: "odoo"
  ODOO_DB_NAME: "{db_name}"
  ODOO_DB_SSLMODE: "{o['db_sslmode']}"
  ODOO_DBFILTER: "^{db_name}$"
  ODOO_PG_MAX_CONNECTIONS_BUDGET: "{p['max_connections']}"
  ODOO_PROXY_MODE: "true"
  ODOO_LIST_DB: "false"
  ODOO_WORKERS: "{o['workers']}"
  ODOO_MAX_CRON_THREADS: "{o['max_cron_threads']}"
  ODOO_DB_MAXCONN: "{o['db_maxconn']}"
  ODOO_LIMIT_MEMORY_SOFT: "{o['limit_memory_soft']}"
  ODOO_LIMIT_MEMORY_HARD: "{o['limit_memory_hard']}"
  ODOO_LIMIT_TIME_CPU: "{o['limit_time_cpu']}"
  ODOO_LIMIT_TIME_REAL: "{o['limit_time_real']}"
  ODOO_LOG_LEVEL: "info"
"""
    secret_example = f"""# Plantilla SIN secretos reales. Usa External Secrets Operator, SealedSecrets o tu gestor de K8s.
apiVersion: v1
kind: Secret
metadata:
  name: {k8s_name}-odoo-secrets
type: Opaque
stringData:
  odoo_db: "REPLACE_WITH_DB_PASSWORD"
  odoo_admin_passwd: "REPLACE_WITH_ADMIN_PASSWORD"
"""
    deployment = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {k8s_name}-odoo
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: {k8s_name}-odoo
  template:
    metadata:
      labels:
        app: {k8s_name}-odoo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 60
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        fsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: odoo
          # Fija la imagen construida por digest @sha256:... desde tu registro privado
          image: registry.example.com/{k8s_name}-odoo:{series}@sha256:REPLACE_WITH_IMAGE_DIGEST
          imagePullPolicy: IfNotPresent
          envFrom:
            - configMapRef:
                name: {k8s_name}-odoo-config
          ports:
            - name: http
              containerPort: 8069
            - name: gevent
              containerPort: 8072
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "{max(0.5, round(o['cpus'] * 0.5, 2))}"
              memory: "{max(512, o['ram_mib'] // 2)}Mi"
            limits:
              cpu: "{o['cpus']}"
              memory: "{o['ram_mib']}Mi"
          readinessProbe:
            httpGet:
              path: /web/health
              port: http
            initialDelaySeconds: 20
            periodSeconds: 15
          livenessProbe:
            httpGet:
              path: /web/health
              port: http
            initialDelaySeconds: 60
            periodSeconds: 30
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: odoo-data
              mountPath: /var/lib/odoo
            - name: secrets
              mountPath: /run/secrets
              readOnly: true
      volumes:
        - name: tmp
          emptyDir: {{}}
        - name: odoo-data
          persistentVolumeClaim:
            claimName: {k8s_name}-filestore
        - name: secrets
          secret:
            secretName: {k8s_name}-odoo-secrets
            defaultMode: 0400
"""
    service = f"""apiVersion: v1
kind: Service
metadata:
  name: {k8s_name}-odoo
spec:
  type: ClusterIP
  selector:
    app: {k8s_name}-odoo
  ports:
    - name: http
      port: 8069
      targetPort: http
    - name: gevent
      port: 8072
      targetPort: gevent
"""
    netpol = f"""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {k8s_name}-odoo-netpol
spec:
  podSelector:
    matchLabels:
      app: {k8s_name}-odoo
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - ports:
        - protocol: TCP
          port: 8069
        - protocol: TCP
          port: 8072
  egress:
    - ports:
        - protocol: TCP
          port: 5432
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
"""
    return {
        "k8s/configmap.yaml": configmap,
        "k8s/secret.example.yaml": secret_example,
        "k8s/deployment.yaml": deployment,
        "k8s/service.yaml": service,
        "k8s/networkpolicy.yaml": netpol,
    }


def render_readme_deploy(
    slug: str,
    series: str,
    repos: list[dict],
    sizing_plan: dict,
    *,
    with_ci: bool,
    with_k8s: bool,
) -> str:
    addon_count = sum(len(r["addons"]) for r in repos)
    profile = sizing_plan["profile"]
    o = sizing_plan["odoo"]
    p = sizing_plan["postgresql"]
    extras = []
    if with_ci:
        extras.append("- `ci/` · Plantillas GitHub Actions / GitLab CI + `audit-release.sh` (Compose + Trivy).")
    if with_k8s:
        extras.append("- `k8s/` · Manifiestos Kubernetes endurecidos (Deployment, ConfigMap, Secret, Service, NetworkPolicy).")
    extras_block = ("\n## Extras incluidos\n\n" + "\n".join(extras) + "\n") if extras else ""
    db_mode_label = (
        "PostgreSQL 17 privado en Docker Compose"
        if sizing_plan["include_db"]
        else "PostgreSQL externo/gestionado en red privada con TLS (`ODOO_DB_SSLMODE=require`)"
    )
    return f"""# Despliegue de producción · {slug} (Odoo {series} · perfil `{profile}`)

Paquete exportado por **Odoo Workbench** con **{addon_count} módulo(s)** listos para producción.

## Topología y dimensionamiento calculado (candidato inicial para staging)

- **Perfil:** `{profile}` · **Base de datos:** {db_mode_label}
- **Servidor base usado en el cálculo:** {sizing_plan['host']['cpus']} vCPU · {sizing_plan['host']['ram_gb']} GiB RAM
- **Odoo (`odoo.conf` en runtime):** `workers={o['workers']}`, `max_cron_threads={o['max_cron_threads']}`, `db_maxconn={o['db_maxconn']}`, `limit_memory_soft={o['limit_memory_soft']}`, `limit_memory_hard={o['limit_memory_hard']}`, `limit_time_cpu={o['limit_time_cpu']}s`, `limit_time_real={o['limit_time_real']}s`, cgroup `{o['cpus']} vCPU / {o['mem_limit']}`
- **PostgreSQL 17 (ver `etc/postgresql-{profile}.conf.example`):** `shared_buffers={p['shared_buffers']}`, `work_mem={p['work_mem']}`, `effective_cache_size={p['effective_cache_size']}`, `max_connections={p['max_connections']}`
- **Techo de conexiones Odoo:** `({o['workers']} + {o['max_cron_threads']} + 1) × {o['db_maxconn']} = {(o['workers'] + o['max_cron_threads'] + 1) * o['db_maxconn']}` (reservado debajo de `{p['max_connections']}`).

## Seguridad aplicada (Multi-stage, cero `sed`, cero secretos en la imagen)

1. **Dockerfile Multi-stage:** dependencias Python y permisos de addons se construyen en etapas separadas; la imagen `runtime` final no contiene compiladores ni caché de `pip`.
2. **Puerta pre-export:** los módulos pasaron validación estática y revisión de seguridad antes de empaquetarse.
3. **Configuración en runtime:** `/usr/local/bin/odoo-entrypoint.py` (Python stdlib) valida variables de `.env.production`, escapa `%` → `%%`, lee contraseñas desde `/run/secrets/*` y escribe `/tmp/odoo-runtime.conf` en `tmpfs` (`0600`, rootfs `read_only: true`).
4. **Redeploy ágil por `.env.production`:** todos los límites (`ODOO_MEM_LIMIT`, `ODOO_CPUS`, `PG_SHARED_BUFFERS`, etc.) vienen de `.env.production`. Para ajustar parámetros sin reconstruir la imagen: edita `.env.production` y ejecuta `./deploy.sh redeploy`.

## Pasos en el servidor

```sh
# 1. Verificar integridad del paquete
sha256sum -c SHA256SUMS

# 2. Preparar variables operativas NO secretas
cp .env.production.example .env.production
# Edita .env.production si deseas ajustar recursos, dominio o puerto

# 3. Generar secretos locales fuera de Git y fuera de la imagen
./deploy.sh init-secrets

# 4. Construir imagen Multi-stage limpia y validar configuración
./deploy.sh build
./deploy.sh check

# 5. Inicializar base (solo la primera vez) y arrancar
./deploy.sh init
./deploy.sh up
```

## Operación y verificación

- Aplicar cambios de `.env.production` sin reconstruir la imagen: `./deploy.sh redeploy`
- Actualizar módulos: `./deploy.sh upgrade mi_modulo`
- Respaldo coordinado (BD + filestore + SHA256SUMS): `./deploy.sh backup`
- Ensayar restauración del respaldo sin tocar producción: `./deploy.sh restore-check ./backups/<TIMESTAMP>`
- Auditar el Compose con digest `@sha256:...`: `./deploy.sh audit`
{extras_block}"""
