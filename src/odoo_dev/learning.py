"""Opt-in local learning on use. Only a private directory binding persists."""
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile

from .guidance import major_version, normalize
from .learning_rules import RULES, classify, verify
from .sources import resolve_source

MAX_BYTES = 65536
MAX_FILES = 500
CONFIG = "learning-sources.json"
ERRORS = (ValueError, OSError, SyntaxError, RecursionError, TypeError, AttributeError, OverflowError)
# Secondary quarantine only. The primary boundary is generating output exclusively from RULES.
PRIVATE = re.compile(
    r"(?i)(?:\b[a-z][\w+.-]{0,30}://|[\w.+-]@[\w.-]{1,253}\.[a-z]{2,}|/(?:users|home)/|"
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b|-----begin |\b(?:akia|asia)[a-z0-9]{16}\b|"
    r"""(?:password|passwd|contrasena|secret|token|api[_-]?key|access[_-]?key)['"]?\s*[:=]|"""
    r"\bbearer\s+\S+|\b(?:gh[pousr]_|github_pat_|sk-)[\w-]{12,})"
)


def _config():
    return Path.home() / ".config/odoo-dev/private/learning" / CONFIG


def _check_owner(path, directory=False):
    mode = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if (not expected(mode.st_mode) or mode.st_mode & 0o077 or path.resolve() != path
            or mode.st_uid != os.getuid() or not directory and mode.st_nlink != 1):
        raise ValueError("Unsafe local settings")


def _settings():
    path = _config()
    if not path.exists() and not path.is_symlink():
        return {}
    _check_owner(path.parent, True)
    _check_owner(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Invalid settings size")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or any(
        k != str(major_version(k)) or not isinstance(v, str) or not Path(v).is_absolute()
        for k, v in data.items()
    ):
        raise ValueError("Invalid local settings")
    return data


def _save(data):
    path = _config()
    if path.parent.resolve() != path.parent:
        raise ValueError("Unsafe local settings")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _check_owner(path.parent, True)
    with NamedTemporaryFile("w", dir=path.parent, delete=False) as tmp:
        try:
            json.dump(data, tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def _candidate(text, major):
    text = text.replace("\r\n", "\n")
    if "\x00" in text or PRIVATE.search(normalize(text)):
        return "private"
    if not text.startswith("---\n"):
        return "format"
    header, sep, body = text[4:].partition("\n---\n")
    if not sep or len(header) > 8192:
        return "format"
    # Restricted scalar metadata. No YAML tags, links, includes or commands are interpreted.
    fields = {}
    for line in header.splitlines():
        if not line.strip() or line.startswith(("  - ", "#")):
            continue
        match = re.fullmatch(r"([a-zA-Z_][\w-]*):[ \t]*(.*)", line)
        if not match or match[1] in fields:
            return "format"
        fields[match[1]] = match[2].strip()
    if (fields.get("type") != "error" or fields.get("status") not in ("active", "resolved")
            or fields.get("confidence") != "confirmed"):
        return "unconfirmed"
    try:
        when = date.fromisoformat(fields.get("last_verified", ""))
    except ValueError:
        return "date"
    if when > date.today() or fields["last_verified"] != when.isoformat():
        return "date"
    for field in ("odoo_version", "version", "series"):
        if field in fields and fields[field] not in (str(major), f"{major}.0"):
            return "series"
    body = normalize(body)
    if any(int(v) != major for v in re.findall(r"\bodoo\s*v?(1[5-9]|20)\b", body)):
        return "series"
    parts = re.split(r"^##[ \t]+([^\n]+)\n", body, flags=re.M)
    for name in ("sintoma", "causa", "correccion"):
        values = [parts[i+1].strip() for i in range(1, len(parts), 2)
                  if parts[i].strip().split(" ", 1)[0] == name]
        if len(values) != 1 or len(values[0]) < 5 or values[0] in ("pendiente", "por confirmar"):
            return "evidence"
    return classify(body) or "unknown"


def _read_at(fd, name):
    # Only regular direct children of the registered directory, bounded even if replaced.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BYTES:
            return "unsafe"
        raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES or len(raw) != info.st_size:
            return "unsafe"
        return raw.decode("utf-8-sig")


def _scan(folder, major, only=None):
    if os.name != "posix" or folder.resolve(strict=True) != folder or not folder.is_dir():
        raise ValueError("Unsafe directory")
    counts, candidates = Counter(), Counter()
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with os.scandir(fd) as entries:
            for entry in entries:
                if entry.name.startswith(".") or not entry.name.endswith(".md"):
                    continue
                counts["seen"] += 1
                if counts["seen"] > MAX_FILES:
                    raise ValueError("Too many files")
                try:
                    if not entry.is_file(follow_symlinks=False):
                        counts["unsafe"] += 1
                        continue
                    raw = _read_at(fd, entry.name)
                    key = _candidate(raw, major) if raw != "unsafe" else "unsafe"
                except ERRORS:
                    key = "unsafe"
                if key in RULES:
                    candidates[key] += 1
                else:
                    counts[key] += 1
    finally:
        os.close(fd)
    active = {}
    if candidates and (only is None or candidates.keys() & only):
        try:
            root = resolve_source(major)[1]
        except ERRORS:
            root = None
        for key in sorted(candidates):
            if only is not None and key not in only:
                continue
            try:
                passed = root is not None and verify(key, root, major)
            except ERRORS:
                passed = False
            if not passed:
                counts["unverified"] += candidates[key]
                continue
            counts["duplicates"] += candidates[key] - 1
            rule = RULES[key]
            active[key] = {"series": f"{major}.0", "verification": "synthetic-xml" if key == "xml-comment" else "static-source",
                           "fact": rule.fact, "control": rule.control}
    return active, dict(+counts)


def current(major, only=None):
    """Refresh in memory before use. Ignore any failure without exposing private diagnostics."""
    if not major or only is not None and not only.intersection(RULES):
        return {}
    try:
        folder = _settings().get(str(major))
        return _scan(Path(folder), major, only)[0] if folder else {}
    except ERRORS:
        return {}


def supplement(version):
    active = current(major_version(version)) if version else {}
    if not active:
        return ""
    parts = ["", "## Comprobaciones locales por serie", "",
             "Hechos de la fuente local o controles XML sintéticos. Falta validar el incidente en Odoo."]
    for key, row in active.items():
        parts.append(f"- **{key}** · {row['series']} · {row['fact']} {row['control']}")
    return "\n".join(parts) + "\n"


def configure(parser):
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode, help_text in (
        ("enable", "Activar una carpeta privada por serie y comprobarla."),
        ("sync", "Volver a comprobar las notas y las fuentes sin guardar su contenido."),
        ("status", "Consultar el estado sin leer las notas."),
        ("disable", "Desactivar la carpeta de una serie."),
    ):
        cmd = sub.add_parser(mode, help=help_text, description=help_text)
        cmd.add_argument("-v", "--odoo-version", required=mode in ("enable", "disable"), default="")
        if mode == "enable":
            cmd.add_argument("directory", type=Path)


def execute(args):
    if os.name != "posix" and args.mode != "status":
        return {"ok": False, "error": "El lector privado de notas requiere permisos POSIX. Usa Linux, macOS o WSL."}
    try:
        data = _settings()
        key = str(major_version(args.odoo_version)) if args.odoo_version else ""
        if args.mode == "enable":
            path = args.directory.expanduser().absolute()
            if not path.is_dir() or path.is_symlink() or path.resolve() != path:
                raise ValueError("Invalid directory")
            if key in data and data[key] != str(path):
                return {"ok": False, "error": "Desactiva la carpeta anterior de esta serie antes de sustituirla."}
            data[key] = str(path)
        elif args.mode == "disable":
            data.pop(key, None)
            if not args.dry_run:
                _save(data)
        selected = [k for k in sorted(data) if not key or key == k]
        report = {"ok": True, "automatic": "on-use", "enabled": sorted(data)}
        if args.mode in ("sync", "enable"):
            report["checks"] = {}
            for item in selected:
                active, counts = _scan(Path(data[item]), int(item))
                report["checks"][item] = {"active": sorted(active), "counts": counts}
            if args.mode == "enable" and not args.dry_run:
                _save(data)
        return report
    except ERRORS:
        return {"ok": False, "error": "Revisa la serie, carpeta local, permisos y límites. Se omitieron los detalles privados."}
