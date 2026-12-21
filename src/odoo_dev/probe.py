"""Read-only live Odoo instance inspector (XML-RPC 15–18 and JSON-2 REST 19+).

Pure Python standard library. Never stores passwords or API keys in profiles,
never performs write operations, enforces HTTPS for remote hosts (loopback-only
for plain HTTP), and supports --dry-run offline previews.
"""
from __future__ import annotations

from html import escape as _xml_escape
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse

from defusedxml import ElementTree as DefusedET
from defusedxml.common import DefusedXmlException

ALLOWED_METHODS = frozenset({"fields_get", "get_view", "search_read"})
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
BLOCKED_HOSTS = frozenset({"169.254.169.254", "metadata.google.internal"})
PROTOCOLS = ("auto", "json2", "xmlrpc")
VIEW_TYPES = ("form", "list", "tree", "search", "kanban", "calendar", "pivot", "graph")

PROFILE_RE = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")
DB_RE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")
ENV_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
MODEL_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_.]*$")
FIELD_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

MAX_RESPONSE_BYTES = 524_288
MAX_LIMIT = 100


def profiles_path() -> Path:
    custom = os.environ.get("ODOO_DEV_PROFILES", "").strip()
    if custom:
        return Path(custom).expanduser()
    return Path.home() / ".config" / "odoo-dev" / "probe-profiles.json"


def validate_url(raw: str) -> tuple[str, str, int, str]:
    """Validate target Odoo URL: HTTPS required remotely; HTTP allowed only on loopback."""
    value = (raw or "").strip().rstrip("/")
    if not value:
        raise ValueError("Indica la URL de la instancia Odoo (ej. http://127.0.0.1:8069 o https://staging.ejemplo.com).")
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Solo se permiten esquemas http:// (loopback) o https://.")
    if parsed.username or parsed.password:
        raise ValueError("No incluyas usuario ni contraseña en la URL; usa --login y --token-env.")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("Indica solo la URL base del servidor Odoo sin ruta, query ni fragmento.")
    host = (parsed.hostname or "").lower()
    if not host:
        raise ValueError("URL de Odoo sin host válido.")
    if host in BLOCKED_HOSTS:
        raise ValueError("Destino bloqueado por política de seguridad.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_multicast:
            raise ValueError("Dirección IP de enlace local o multicast no permitida.")
    except ValueError as exc:
        if "no permitida" in str(exc):
            raise
    if parsed.scheme == "http" and host not in LOOPBACK_HOSTS:
        raise ValueError("HTTP sin cifrar solo se permite en loopback (127.0.0.1, localhost o ::1). Usa https:// para servidores remotos.")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("Puerto inválido en la URL de Odoo.") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Puerto fuera de rango (1–65535).")
    display_host = f"[{host}]" if ":" in host else host
    default_port = (parsed.scheme == "https" and port == 443) or (parsed.scheme == "http" and port == 80)
    normalized = f"{parsed.scheme}://{display_host}" + ("" if default_port else f":{port}")
    return parsed.scheme, host, port, normalized


def _load_profiles() -> dict[str, dict]:
    path = profiles_path()
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("El archivo de perfiles no puede ser un enlace simbólico.")
    if not path.exists():
        return {}
    if not path.is_file() or path.stat().st_size > 131_072:
        raise ValueError("Archivo de perfiles inválido o demasiado grande.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
        raise ValueError("Formato de perfiles inválido.")
    return data["profiles"]


def _save_profiles(profiles: dict[str, dict]) -> Path:
    path = profiles_path()
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("El destino de perfiles no puede ser un enlace simbólico.")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as tmp:
        json.dump({"schema": 1, "profiles": profiles}, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
        staged = Path(tmp.name)
    staged.chmod(0o600)
    staged.replace(path)
    return path


def list_profiles() -> dict:
    profiles = _load_profiles()
    rows = []
    for name, cfg in sorted(profiles.items()):
        env_var = cfg.get("token_env", "")
        rows.append({
            "name": name,
            "url": cfg.get("url", ""),
            "database": cfg.get("database", ""),
            "login": cfg.get("login", ""),
            "token_env": env_var,
            "token_present": bool(env_var and os.environ.get(env_var)),
            "protocol": cfg.get("protocol", "auto"),
        })
    return {"ok": True, "read_only": True, "path": str(profiles_path()), "profiles": rows}


def add_profile(
    name: str,
    *,
    url: str,
    database: str,
    token_env: str,
    login: str = "",
    protocol: str = "auto",
    dry_run: bool = False,
) -> dict:
    if not PROFILE_RE.fullmatch(name or ""):
        raise ValueError("Nombre de perfil inválido (usa minúsculas, números, guion o guion bajo, ej. dev19).")
    _, _, _, normalized_url = validate_url(url)
    if not DB_RE.fullmatch(database or ""):
        raise ValueError("Nombre de base de datos inválido.")
    if not ENV_RE.fullmatch(token_env or ""):
        raise ValueError("Indica el nombre de la variable de entorno del token/clave (ej. ODOO_API_KEY), nunca el secreto literal.")
    if protocol not in PROTOCOLS:
        raise ValueError(f"Protocolo inválido. Usa uno de: {', '.join(PROTOCOLS)}.")
    entry = {
        "url": normalized_url,
        "database": database,
        "login": (login or "").strip(),
        "token_env": token_env,
        "protocol": protocol,
    }
    if dry_run:
        return {"ok": True, "status": "would_save", "dry_run": True, "name": name,
                "path": str(profiles_path()), **entry}
    profiles = _load_profiles()
    profiles[name] = entry
    saved = _save_profiles(profiles)
    return {"ok": True, "status": "saved", "name": name, "path": str(saved), **entry}


def remove_profile(name: str, *, dry_run: bool = False) -> dict:
    if not PROFILE_RE.fullmatch(name or ""):
        raise ValueError("Nombre de perfil inválido.")
    profiles = _load_profiles()
    if name not in profiles:
        raise ValueError(f"No existe el perfil '{name}'.")
    if dry_run:
        return {"ok": True, "status": "would_remove", "dry_run": True, "name": name}
    profiles.pop(name)
    _save_profiles(profiles)
    return {"ok": True, "status": "removed", "name": name}


def _resolve_target(*, profile: str = "", url: str = "", database: str = "",
                    token_env: str = "", login: str = "", protocol: str = "") -> dict:
    cfg = {}
    if profile:
        profiles = _load_profiles()
        if profile not in profiles:
            raise ValueError(f"Perfil '{profile}' no encontrado. Usa odoo-dev probe profile list.")
        cfg = dict(profiles[profile])
    final_url = url or cfg.get("url", "")
    final_db = database or cfg.get("database", "")
    final_env = token_env or cfg.get("token_env", "")
    final_login = login or cfg.get("login", "")
    final_proto = protocol or cfg.get("protocol", "auto")

    scheme, host, port, normalized = validate_url(final_url)
    if not DB_RE.fullmatch(final_db or ""):
        raise ValueError("Indica una base de datos válida con --db o un perfil.")
    if not ENV_RE.fullmatch(final_env or ""):
        raise ValueError("Indica la variable de entorno con --token-env (ej. ODOO_API_KEY) o un perfil.")
    if final_proto not in PROTOCOLS:
        raise ValueError(f"Protocolo inválido. Usa uno de: {', '.join(PROTOCOLS)}.")
    return {
        "profile": profile or None,
        "scheme": scheme,
        "host": host,
        "port": port,
        "url": normalized,
        "database": final_db,
        "login": final_login,
        "token_env": final_env,
        "protocol": final_proto,
    }


def _http_json(target: dict, path: str, payload: dict, *, headers: dict[str, str] | None = None,
               timeout: int = 20) -> tuple[int, dict]:
    if target["scheme"] == "https":
        conn = http.client.HTTPSConnection(
            target["host"], target["port"], timeout=timeout, context=ssl.create_default_context()
        )
    else:
        conn = http.client.HTTPConnection(target["host"], target["port"], timeout=timeout)
    req_headers = {"Content-Type": "application/json", "User-Agent": "odoo-dev-probe"}
    if headers:
        req_headers.update(headers)
    try:
        conn.request("POST", path, body=json.dumps(payload).encode("utf-8"), headers=req_headers)
        response = conn.getresponse()
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Respuesta de Odoo demasiado grande; reduce --limit o los campos solicitados.")
        data = json.loads(raw.decode("utf-8")) if raw else {}
        return response.status, data if isinstance(data, dict) else {"result": data}
    except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
        raise ConnectionError(f"No se pudo conectar con {target['url']}: {type(exc).__name__}.") from exc
    except (ValueError, UnicodeDecodeError) as exc:
        if "demasiado grande" in str(exc):
            raise
        raise ValueError("Respuesta no válida de la instancia Odoo.") from exc
    finally:
        conn.close()


class _XmlRpcFault(ValueError):
    def __init__(self, fault_code: int | str, fault_string: str = ""):
        super().__init__(f"Odoo (XML-RPC) devolvió fallo {fault_code}.")
        self.faultCode = fault_code
        self.faultString = fault_string


def _encode_xmlrpc_value(val: object) -> str:
    if val is None:
        return "<value><nil/></value>"
    if isinstance(val, bool):
        return f"<value><boolean>{1 if val else 0}</boolean></value>"
    if isinstance(val, int):
        return f"<value><int>{val}</int></value>"
    if isinstance(val, float):
        return f"<value><double>{val!r}</double></value>"
    if isinstance(val, str):
        return f"<value><string>{_xml_escape(val)}</string></value>"
    if isinstance(val, (list, tuple)):
        items = "".join(_encode_xmlrpc_value(v) for v in val)
        return f"<value><array><data>{items}</data></array></value>"
    if isinstance(val, dict):
        members = "".join(
            f"<member><name>{_xml_escape(str(k))}</name>{_encode_xmlrpc_value(v)}</member>"
            for k, v in val.items()
        )
        return f"<value><struct>{members}</struct></value>"
    raise ValueError(f"Tipo XML-RPC no soportado: {type(val).__name__}.")


def _decode_xmlrpc_value(value_elem) -> object:
    children = list(value_elem)
    if not children:
        return value_elem.text or ""
    child = children[0]
    tag = child.tag
    if tag in ("string",):
        return child.text or ""
    if tag in ("int", "i4", "i8"):
        return int((child.text or "0").strip())
    if tag == "boolean":
        return (child.text or "0").strip() in ("1", "true")
    if tag == "double":
        return float((child.text or "0").strip())
    if tag == "nil":
        return None
    if tag == "array":
        data = child.find("data")
        return [_decode_xmlrpc_value(v) for v in (data.findall("value") if data is not None else ())]
    if tag == "struct":
        out: dict[str, object] = {}
        for member in child.findall("member"):
            name_el = member.find("name")
            val_el = member.find("value")
            if name_el is not None and val_el is not None:
                out[name_el.text or ""] = _decode_xmlrpc_value(val_el)
        return out
    return child.text or ""


class _DefusedXmlRpcProxy:
    """Safe XML-RPC client using http.client + defusedxml (mitigates XXE and XML bombs)."""

    def __init__(self, target: dict, endpoint: str, timeout: int):
        self._target = target
        self._endpoint = endpoint
        self._timeout = timeout

    def _invoke(self, method_name: str, params: tuple) -> object:
        params_xml = "".join(f"<param>{_encode_xmlrpc_value(p)}</param>" for p in params)
        payload = (
            '<?xml version="1.0" encoding="utf-8"?>'
            f"<methodCall><methodName>{_xml_escape(method_name)}</methodName>"
            f"<params>{params_xml}</params></methodCall>"
        ).encode("utf-8")
        t = self._target
        if t["scheme"] == "https":
            conn = http.client.HTTPSConnection(
                t["host"], t["port"], timeout=self._timeout, context=ssl.create_default_context()
            )
        else:
            conn = http.client.HTTPConnection(t["host"], t["port"], timeout=self._timeout)
        try:
            conn.request(
                "POST", self._endpoint, body=payload,
                headers={"Content-Type": "text/xml; charset=utf-8", "User-Agent": "odoo-dev-probe"},
            )
            resp = conn.getresponse()
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ValueError("Respuesta XML-RPC de Odoo demasiado grande.")
            if resp.status != 200:
                raise ConnectionError(f"XML-RPC HTTP {resp.status}")
            root = DefusedET.fromstring(raw)
        except (DefusedXmlException, DefusedET.ParseError) as exc:
            raise ValueError("Respuesta XML-RPC insegura o malformada.") from exc
        finally:
            conn.close()
        fault = root.find("fault/value")
        if fault is not None:
            info = _decode_xmlrpc_value(fault)
            code = info.get("faultCode", "?") if isinstance(info, dict) else "?"
            msg = str(info.get("faultString", "")) if isinstance(info, dict) else ""
            raise _XmlRpcFault(code, msg)
        val = root.find("params/param/value")
        return _decode_xmlrpc_value(val) if val is not None else None

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *params: self._invoke(name, params)


def _xmlrpc_proxy(target: dict, endpoint: str, timeout: int):
    return _DefusedXmlRpcProxy(target, endpoint, timeout)


def _detect_version_info(target: dict, timeout: int) -> dict:
    """Detect server version via /web/webclient/version_info or XML-RPC common.version()."""
    try:
        status, body = _http_json(target, "/web/webclient/version_info", {"jsonrpc": "2.0", "params": {}}, timeout=timeout)
        if status == 200:
            info = body.get("result") if isinstance(body.get("result"), dict) else body
            if isinstance(info, dict) and info.get("server_version"):
                return {
                    "server_version": str(info["server_version"]),
                    "server_serie": str(info.get("server_serie", "")),
                    "protocol_hint": "json2" if _major_from_version(str(info["server_version"])) >= 19 else "xmlrpc",
                }
    except (ConnectionError, ValueError):
        pass
    try:
        common = _xmlrpc_proxy(target, "/xmlrpc/2/common", timeout)
        info = common.version()
        if isinstance(info, dict) and info.get("server_version"):
            return {
                "server_version": str(info["server_version"]),
                "server_serie": str(info.get("server_serie", "")),
                "protocol_hint": "json2" if _major_from_version(str(info["server_version"])) >= 19 else "xmlrpc",
            }
    except (OSError, http.client.HTTPException, ValueError, ssl.SSLError) as exc:
        raise ConnectionError(f"No se pudo consultar la versión de {target['url']}: {type(exc).__name__}.") from exc
    raise ConnectionError(f"No se pudo identificar la versión de Odoo en {target['url']}.")


def _major_from_version(version_str: str) -> int:
    match = re.search(r"(\d+)(?:\.\d+)?", version_str or "")
    return int(match.group(1)) if match else 0


def _call_readonly(target: dict, model: str, method: str, *, args: list | None = None,
                   kwargs: dict | None = None, timeout: int = 20) -> tuple[str, object]:
    if method not in ALLOWED_METHODS:
        raise ValueError(f"Operación '{method}' bloqueada: odoo-dev probe es estrictamente de solo lectura.")
    if not MODEL_RE.fullmatch(model or ""):
        raise ValueError("Nombre técnico de modelo inválido.")
    secret = os.environ.get(target["token_env"], "")
    if not secret:
        raise ValueError(f"Falta la variable de entorno {target['token_env']} con la clave/API key de Odoo.")

    proto = target["protocol"]
    if proto == "auto":
        info = _detect_version_info(target, timeout)
        proto = info["protocol_hint"]

    if proto == "json2":
        payload = dict(kwargs or {})
        if method == "search_read" and args:
            payload.setdefault("domain", args[0])
        elif method == "fields_get" and args:
            payload.setdefault("allfields", args[0])
        headers = {
            "Authorization": f"Bearer {secret}",
            "X-Odoo-Database": target["database"],
        }
        status, data = _http_json(target, f"/json/2/{model}/{method}", payload, headers=headers, timeout=timeout)
        if status == 401 or status == 403:
            raise PermissionError("Autenticación o permisos rechazados por Odoo (JSON-2).")
        if status != 200:
            raise ValueError(f"Odoo (JSON-2) respondió HTTP {status}.")
        return "json2", data.get("result", data)

    # XML-RPC (Odoo 15–18)
    if not target["login"]:
        raise ValueError("El protocolo XML-RPC requiere --login (usuario de Odoo) junto con --token-env.")
    try:
        common = _xmlrpc_proxy(target, "/xmlrpc/2/common", timeout)
        uid = common.authenticate(target["database"], target["login"], secret, {})
        if not uid:
            raise PermissionError("Credenciales rechazadas por Odoo (XML-RPC).")
        obj = _xmlrpc_proxy(target, "/xmlrpc/2/object", timeout)
        result = obj.execute_kw(target["database"], uid, secret, model, method, args or [], kwargs or {})
        return "xmlrpc", result
    except _XmlRpcFault as exc:
        raise ValueError(f"Odoo (XML-RPC) devolvió fallo {exc.faultCode}.") from exc
    except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
        raise ConnectionError(f"Error de red XML-RPC hacia {target['url']}: {type(exc).__name__}.") from exc


def _validate_timeout(timeout: int) -> int:
    if type(timeout) is not int or not 3 <= timeout <= 60:
        raise ValueError("El tiempo límite (--timeout) debe ser un entero entre 3 y 60 segundos.")
    return timeout


def _base_meta(target: dict, action: str) -> dict:
    return {
        "action": action,
        "profile": target["profile"],
        "url": target["url"],
        "database": target["database"],
        "protocol_configured": target["protocol"],
        "token_env": target["token_env"],
        "token_present": bool(os.environ.get(target["token_env"])),
        "read_only": True,
        "advisory_only": True,
        "runtime_validation": "not-run",
    }


def probe_check(*, profile: str = "", url: str = "", database: str = "", token_env: str = "",
                login: str = "", protocol: str = "", timeout: int = 20, dry_run: bool = False) -> dict:
    timeout = _validate_timeout(timeout)
    target = _resolve_target(profile=profile, url=url, database=database,
                             token_env=token_env, login=login, protocol=protocol)
    meta = _base_meta(target, "check")
    if dry_run:
        return {**meta, "ok": True, "status": "preview", "dry_run": True}
    info = _detect_version_info(target, timeout)
    effective_proto, rows = _call_readonly(
        {**target, "protocol": info["protocol_hint"] if target["protocol"] == "auto" else target["protocol"]},
        "ir.module.module", "search_read",
        args=[[("name", "=", "base")]],
        kwargs={"fields": ["name", "state", "installed_version"], "limit": 1},
        timeout=timeout,
    )
    return {
        **meta,
        "ok": True,
        "status": "connected",
        "protocol_used": effective_proto,
        "server_version": info["server_version"],
        "server_serie": info["server_serie"],
        "base_module": rows[0] if isinstance(rows, list) and rows else None,
    }


def probe_modules(*, profile: str = "", url: str = "", database: str = "", token_env: str = "",
                  login: str = "", protocol: str = "", state: str = "installed",
                  filter_text: str = "", limit: int = 50, timeout: int = 20, dry_run: bool = False) -> dict:
    timeout = _validate_timeout(timeout)
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"Usa --limit entre 1 y {MAX_LIMIT}.")
    if state not in ("installed", "uninstalled", "to upgrade", "all"):
        raise ValueError("Usa --state installed, uninstalled, 'to upgrade' o all.")
    target = _resolve_target(profile=profile, url=url, database=database,
                             token_env=token_env, login=login, protocol=protocol)
    meta = _base_meta(target, "modules")
    if dry_run:
        return {**meta, "ok": True, "status": "preview", "dry_run": True, "state": state, "limit": limit}
    domain = []
    if state != "all":
        domain.append(["state", "=", state])
    if filter_text.strip():
        domain.append(["name", "ilike", filter_text.strip()[:80]])
    proto, rows = _call_readonly(
        target, "ir.module.module", "search_read",
        args=[domain],
        kwargs={"fields": ["name", "installed_version", "state", "shortdesc", "author"], "limit": limit},
        timeout=timeout,
    )
    items = rows if isinstance(rows, list) else []
    return {**meta, "ok": True, "status": "ok", "protocol_used": proto, "count": len(items), "modules": items}


def probe_fields(model: str, *, profile: str = "", url: str = "", database: str = "", token_env: str = "",
                 login: str = "", protocol: str = "", filter_text: str = "",
                 timeout: int = 20, dry_run: bool = False) -> dict:
    timeout = _validate_timeout(timeout)
    if not MODEL_RE.fullmatch(model or ""):
        raise ValueError("Nombre técnico de modelo inválido (ej. res.partner).")
    target = _resolve_target(profile=profile, url=url, database=database,
                             token_env=token_env, login=login, protocol=protocol)
    meta = _base_meta(target, "fields")
    if dry_run:
        return {**meta, "ok": True, "status": "preview", "dry_run": True, "model": model}
    proto, raw = _call_readonly(
        target, model, "fields_get",
        kwargs={"attributes": ["string", "type", "required", "readonly", "store", "relation"]},
        timeout=timeout,
    )
    needle = (filter_text or "").strip().lower()
    fields_list = []
    if isinstance(raw, dict):
        for fname in sorted(raw):
            spec = raw[fname] if isinstance(raw[fname], dict) else {}
            label = str(spec.get("string", ""))
            if needle and needle not in fname.lower() and needle not in label.lower():
                continue
            fields_list.append({
                "name": fname,
                "type": spec.get("type", ""),
                "string": label,
                "required": bool(spec.get("required", False)),
                "readonly": bool(spec.get("readonly", False)),
                "store": bool(spec.get("store", True)),
                "relation": spec.get("relation") or None,
            })
    return {**meta, "ok": True, "status": "ok", "protocol_used": proto, "model": model,
            "count": len(fields_list), "fields": fields_list}


def probe_view(model: str, *, view_type: str = "form", profile: str = "", url: str = "", database: str = "",
               token_env: str = "", login: str = "", protocol: str = "",
               timeout: int = 20, dry_run: bool = False) -> dict:
    timeout = _validate_timeout(timeout)
    if not MODEL_RE.fullmatch(model or ""):
        raise ValueError("Nombre técnico de modelo inválido (ej. sale.order).")
    if view_type not in VIEW_TYPES:
        raise ValueError(f"Tipo de vista inválido. Usa uno de: {', '.join(VIEW_TYPES)}.")
    target = _resolve_target(profile=profile, url=url, database=database,
                             token_env=token_env, login=login, protocol=protocol)
    meta = _base_meta(target, "view")
    if dry_run:
        return {**meta, "ok": True, "status": "preview", "dry_run": True, "model": model, "view_type": view_type}
    proto, raw = _call_readonly(
        target, model, "get_view",
        kwargs={"view_type": view_type},
        timeout=timeout,
    )
    data = raw if isinstance(raw, dict) else {}
    return {
        **meta,
        "ok": True,
        "status": "ok",
        "protocol_used": proto,
        "model": model,
        "view_type": view_type,
        "view_id": data.get("id"),
        "view_name": data.get("name"),
        "arch": data.get("arch", ""),
    }


def probe_search(model: str, *, domain_json: str = "[]", fields_csv: str = "id,display_name",
                 limit: int = 20, profile: str = "", url: str = "", database: str = "",
                 token_env: str = "", login: str = "", protocol: str = "",
                 timeout: int = 20, dry_run: bool = False) -> dict:
    timeout = _validate_timeout(timeout)
    if not MODEL_RE.fullmatch(model or ""):
        raise ValueError("Nombre técnico de modelo inválido.")
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"Usa --limit entre 1 y {MAX_LIMIT}.")
    try:
        domain = json.loads(domain_json or "[]")
    except ValueError as exc:
        raise ValueError("Dominio JSON inválido (ej. '[[\"is_company\",\"=\",true]]').") from exc
    if not isinstance(domain, list):
        raise ValueError("El dominio debe ser una lista JSON.")
    fields = [f.strip() for f in (fields_csv or "id,display_name").split(",") if f.strip()]
    if not fields or any(not FIELD_RE.fullmatch(f) for f in fields):
        raise ValueError("Lista de campos inválida (usa nombres técnicos separados por coma).")
    target = _resolve_target(profile=profile, url=url, database=database,
                             token_env=token_env, login=login, protocol=protocol)
    meta = _base_meta(target, "search")
    if dry_run:
        return {**meta, "ok": True, "status": "preview", "dry_run": True,
                "model": model, "fields": fields, "limit": limit}
    proto, rows = _call_readonly(
        target, model, "search_read",
        args=[domain],
        kwargs={"fields": fields, "limit": limit},
        timeout=timeout,
    )
    records = rows if isinstance(rows, list) else []
    return {**meta, "ok": True, "status": "ok", "protocol_used": proto, "model": model,
            "count": len(records), "records": records}


def configure(parser) -> None:
    subs = parser.add_subparsers(dest="probe_action")

    def target_opts(cmd):
        cmd.add_argument("--profile", default="", help="Perfil guardado en probe-profiles.json.")
        cmd.add_argument("--url", default="", help="URL base de Odoo (http:// solo loopback o https://).")
        cmd.add_argument("--db", default="", help="Nombre de la base de datos.")
        cmd.add_argument("--token-env", default="", help="Variable de entorno con API key o contraseña.")
        cmd.add_argument("--login", default="", help="Usuario de Odoo (requerido en XML-RPC).")
        cmd.add_argument("--protocol", default="", choices=("", *PROTOCOLS), help="auto, json2 (19+) o xmlrpc (15–18).")
        cmd.add_argument("--timeout", type=int, default=20, help="Tiempo límite en segundos (3–60).")

    prof = subs.add_parser("profile", help="Gestionar perfiles locales de solo lectura (sin guardar secretos).")
    prof.add_argument("profile_op", nargs="?", default="list", choices=("list", "add", "remove"))
    prof.add_argument("profile_name", nargs="?", default="", help="Nombre corto del perfil, ej. dev19.")
    prof.add_argument("--url", default="", help="URL base de Odoo.")
    prof.add_argument("--db", default="", help="Base de datos de Odoo.")
    prof.add_argument("--token-env", default="", help="Nombre de la variable de entorno del secreto.")
    prof.add_argument("--login", default="", help="Usuario de Odoo (opcional en JSON-2).")
    prof.add_argument("--protocol", default="auto", choices=PROTOCOLS)

    chk = subs.add_parser("check", help="Confirmar versión del servidor, protocolo y acceso de solo lectura.")
    target_opts(chk)

    mods = subs.add_parser("modules", help="Listar módulos y versiones instaladas en la instancia.")
    target_opts(mods)
    mods.add_argument("--state", default="installed", choices=("installed", "uninstalled", "to upgrade", "all"))
    mods.add_argument("--filter", dest="filter_text", default="", help="Filtrar por nombre técnico.")
    mods.add_argument("--limit", type=int, default=50)

    flds = subs.add_parser("fields", help="Inspeccionar campos reales (fields_get) de un modelo.")
    flds.add_argument("model", help="Nombre técnico del modelo, ej. res.partner.")
    target_opts(flds)
    flds.add_argument("--filter", dest="filter_text", default="", help="Filtrar por nombre o etiqueta.")

    vw = subs.add_parser("view", help="Leer la arquitectura XML efectiva (get_view) de un modelo.")
    vw.add_argument("model", help="Nombre técnico del modelo, ej. sale.order.")
    vw.add_argument("--type", dest="view_type", default="form", choices=VIEW_TYPES)
    target_opts(vw)

    srch = subs.add_parser("search", help="Consultar registros acotados en solo lectura (search_read).")
    srch.add_argument("model", help="Nombre técnico del modelo, ej. res.partner.")
    srch.add_argument("--domain", default="[]", help='Dominio JSON, ej. \'[["is_company","=",true]]\'.')
    srch.add_argument("--fields", default="id,display_name", help="Campos separados por coma.")
    srch.add_argument("--limit", type=int, default=20)
    target_opts(srch)


def execute(args) -> dict:
    op = getattr(args, "probe_action", None)
    if not op:
        return list_profiles()
    if op == "profile":
        if args.profile_op == "list":
            return list_profiles()
        if args.profile_op == "add":
            return add_profile(args.profile_name, url=args.url, database=args.db,
                               token_env=args.token_env, login=args.login,
                               protocol=args.protocol, dry_run=args.dry_run)
        return remove_profile(args.profile_name, dry_run=args.dry_run)

    common = dict(profile=args.profile, url=args.url, database=args.db,
                  token_env=args.token_env, login=args.login, protocol=args.protocol,
                  timeout=args.timeout, dry_run=args.dry_run)
    if op == "check":
        return probe_check(**common)
    if op == "modules":
        return probe_modules(state=args.state, filter_text=args.filter_text, limit=args.limit, **common)
    if op == "fields":
        return probe_fields(args.model, filter_text=args.filter_text, **common)
    if op == "view":
        return probe_view(args.model, view_type=args.view_type, **common)
    if op == "search":
        return probe_search(args.model, domain_json=args.domain, fields_csv=args.fields, limit=args.limit, **common)
    raise ValueError("Subcomando de probe desconocido.")
