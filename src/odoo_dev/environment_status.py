"""On-demand loopback checks. No credentials, remote Docker contexts or container changes."""
from pathlib import Path
import os
import shutil
import socket

from . import workspace
from .probe import _http_json


def _odoo(port):
    target = dict(scheme="http", host="127.0.0.1", port=port, url=f"http://127.0.0.1:{port}")
    try:
        status, data = _http_json(target, "/web/webclient/version_info",
                                  {"jsonrpc": "2.0", "params": {}}, timeout=2)
        body = data.get("result", data)
        if status == 200 and isinstance(body, dict) and body.get("server_version"):
            return f"versión declarada {str(body['server_version'])[:40]}"
        return "respuesta sin identidad de Odoo"
    except (OSError, ValueError):
        return "sin identificación de Odoo"


def _postgres(settings):
    if settings.get("mode") == "docker":
        return "PostgreSQL interno · consulta el estado de Compose"
    if settings.get("pg_host") not in (None, "127.0.0.1", "localhost"):
        return "PostgreSQL · destino no local, sin consultar"
    port = int(settings.get("pg_port") or 5432)
    try:
        from psycopg import pq
    except ImportError:
        pq = None
    if pq is not None:
        state = pq.PGconn.ping(f"host=127.0.0.1 hostaddr=127.0.0.1 port={port} connect_timeout=2".encode())
        label = {pq.Ping.OK: "acepta conexiones", pq.Ping.REJECT: "rechaza conexiones",
                 pq.Ping.NO_RESPONSE: "sin respuesta"}.get(state, "sin verificar")
        return f"PostgreSQL · puerto {port} · {label}"
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=.5):
            status = "TCP abierto · disponibilidad de PostgreSQL sin verificar"
    except OSError:
        status = "sin respuesta TCP"
    return f"PostgreSQL · puerto {port} · {status}"


def _containers(root):
    if os.getenv("DOCKER_HOST") or os.getenv("DOCKER_CONTEXT"):
        return ["Docker · contexto personalizado, sin consultar"]
    paths = [Path("/var/run/docker.sock"), Path.home() / ".docker/run/docker.sock"]
    path = next((p for p in paths if p.is_socket()), None)
    if not path:
        return ["Docker · sin socket local"]
    try:
        import docker
    except ImportError:
        return ["Docker · socket presente, instala el extra lab para métricas de Compose"]
    try:
        with docker.APIClient(base_url=f"unix://{path}", timeout=2) as client:
            label = "com.docker.compose.project.working_dir"
            containers = client.containers(all=True, filters={"label": f"{label}={root}"})
            lines = [f"Docker local · {len(containers)} contenedores asociados a la carpeta"]
            for item in containers[:8]:
                labels = item.get("Labels") or {}
                if labels.get(label) != str(root):
                    continue
                name = labels.get("com.docker.compose.service", "servicio")
                state = item.get("State")
                line = f"{name} · {state} · {item.get('Status', '')}"
                if state == "running":
                    stats = client.stats(item["Id"], stream=False, one_shot=True)
                    used = stats.get("memory_stats", {}).get("usage")
                    if isinstance(used, int):
                        line += f" · {used / 2**20:.0f} MiB"
                lines.append(line)
            return lines
    except (docker.errors.DockerException, OSError, ValueError, KeyError):
        return ["Docker · métricas locales no disponibles"]


def monitor(root):
    settings = workspace.check(root)["settings"] if (root / workspace.MARKER).is_file() else {}
    port = int(settings.get("port") or 8069)
    lines = [f"Contexto local · {root}", "Puertos del proyecto" if settings else
             "Puertos predeterminados · sin asociación confirmada al proyecto",
             f"Odoo · puerto {port} · {_odoo(port)}", _postgres(settings), *_containers(root)]
    disk = shutil.disk_usage(root)
    lines.append(f"Disco local · {disk.free / 2**30:.1f} GiB libres de {disk.total / 2**30:.1f}")
    if hasattr(os, "getloadavg"):
        lines.append(f"Carga media en 1 min · {os.getloadavg()[0]:.2f} · {os.cpu_count()} CPU lógicas")
    return "\n".join(lines + ["Una conexión no confirma la salud ni la base de datos del proyecto."])
