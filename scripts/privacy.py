"""Check local Git candidates or package contents without printing matched values."""
import argparse
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import tempfile
import zipfile

PRIVATE = {".odoo-dev-local", ".plan", "project-notes", "casos-odoo", ".secrets", ".obsidian", "filestore", "pgdata"}
SUFFIXES = (".dump", ".backup", ".log", ".pem", ".key", ".pfx", ".p12", ".kdbx", ".sql.gz", ".sql.bz2", ".sql.xz")
RULES = {
    "personal path": re.compile(rb"(?i)/(?:Users|home)/[a-z0-9._-]+/|[a-z]:[\\/]Users[\\/][^\\/\s]+[\\/]"),
    "embedded credentials": re.compile(rb"(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@"),
    "private key": re.compile(rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
}


def reason(name, data):
    path = PurePosixPath(name)
    filename = path.name.lower()
    if filename.endswith(".md") and data.removeprefix(b"\xef\xbb\xbf").startswith(b"---"):
        front = data[:8192].replace(b"\r\n", b"\n").split(b"\n---", 1)[0]
        if re.search(rb"(?im)^type:[ \t]*['\"]?error\b", front):
            return "private error note"
    if (PRIVATE.union({"graphify-out"}).intersection(part.lower() for part in path.parts)
            or filename.startswith("odoo-review-") and filename.endswith(".html")
            or filename.startswith("odoo-graph-") and filename.endswith(".json")
            or filename.endswith(".html") and b'content="odoo-dev-private-map"' in data
            or filename.endswith(".json") and b'odoo-dev-private-graph' in data
            or filename in {".env", ".pgpass", ".odoorc", "odoo.conf", "mcp.json", "learning-sources.json"}
            or filename.startswith(".env.") and filename != ".env.example"
            or filename.endswith(SUFFIXES)
            or filename.startswith("case-") and filename.endswith(".json")
            or not filename or path.is_absolute() or ".." in path.parts):
        return "private file"
    return next((label for label, pattern in RULES.items() if pattern.search(data)), None)


def git(*args):
    return subprocess.check_output(["git", *args])


def candidates():
    # Check the working tree and the version prepared for commit when it differs.
    for raw in git("ls-files", "-co", "--exclude-standard", "-z").split(b"\0"):
        if not raw:
            continue
        path = Path(raw.decode())
        if path.is_symlink():
            raise SystemExit("Review symlinks before publishing.")
        if path.is_file():
            yield str(path), path.read_bytes()
    for raw in git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z").split(b"\0"):
        if raw:
            yield "index/" + raw.decode(), git("show", ":" + raw.decode())


def package(path):
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as wheel:
            for entry in wheel.infolist():
                if not entry.is_dir():
                    yield entry.filename, wheel.read(entry)
    elif path.name.endswith(".tar.gz"):
        with tarfile.open(path, "r:gz") as source:
            for entry in source:
                if entry.isfile():
                    yield entry.name, source.extractfile(entry).read()
                elif not entry.isdir():
                    raise SystemExit("Review links and special files in the source archive.")
    else:
        raise SystemExit("Expected a wheel or source archive.")


def check(files, patterns_only=False):
    with tempfile.TemporaryDirectory() as tmp:
        count = 0
        for name, data in files:
            count += 1
            problem = reason(name, data)
            if problem:
                raise SystemExit(f"Blocked · {problem} in file #{count}. Review locally before sharing.")
            if not patterns_only:
                # Never extract using paths supplied by archives. Scan each file separately.
                target = Path(tmp) / str(count)
                target.mkdir()
                (target / PurePosixPath(name).name).write_bytes(data)
        if not count:
            raise SystemExit("No files to review.")
        if not patterns_only:
            subprocess.run(["trivy", "fs", "--disable-telemetry", "--offline-scan", "--quiet",
                            "--ignorefile", "/dev/null", "--secret-config", "", "--scanners", "secret",
                            "--exit-code", "1", "--output", "/dev/null", tmp], check=True)
        print(f"Privacy checks passed for {count} files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", nargs="*", type=Path)
    parser.add_argument("--patterns-only", action="store_true")
    args = parser.parse_args()
    if args.packages:
        for archive in args.packages:
            check(package(archive), args.patterns_only)
    else:
        check(candidates(), args.patterns_only)
