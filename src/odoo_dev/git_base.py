"""CLI-only Git baseline. Read local objects without checkout, filters or a shell."""
import asyncio
from contextlib import asynccontextmanager, contextmanager
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from .inventory import MAX_FILE_BYTES
from .impact import MAX_BYTES, MAX_FILES, SUFFIXES, analyze_changes
from .checksums import SKIP


@asynccontextmanager
async def _git(root, *args):
    git = shutil.which("git")
    if not git:
        raise ValueError("Git unavailable. Use --before with a separate baseline directory.")
    env = {key: val for key, val in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    proc = await asyncio.create_subprocess_exec(
        git, "--no-replace-objects", "--no-optional-locks", "-C", str(root), *args,
        env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)
    try:
        yield proc
        if await proc.wait():
            raise ValueError("Cannot read Git baseline. Check local history and --base or use --before.")
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.communicate()


async def _export(root, ref, dest):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./~^-]{0,255}", ref) or ".." in ref:
        raise ValueError("Use one Git commit or ref, e.g. HEAD, HEAD~1 or origin/19.0.")
    async with _git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}") as proc:
        commit = (await proc.stdout.readline()).strip().decode("ascii")
    if not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise ValueError("Expected a Git commit.")
    entries, folders = {}, set()
    async with _git(root, "ls-tree", "-rlz", commit, "--", ".") as proc:
        while True:
            try:
                line = await proc.stdout.readuntil(b"\0")
            except asyncio.IncompleteReadError as exc:
                if exc.partial:
                    raise ValueError("Truncated Git inventory.") from exc
                break
            metadata, raw = line[:-1].split(b"\t", 1)
            mode, kind, oid, size = metadata.split()
            path = Path(raw.decode("utf-8"))
            if path.is_absolute() or path.drive or ".." in path.parts or b"\\" in raw:
                raise ValueError("Invalid path in Git baseline.")
            if any(s.startswith(".") or s in SKIP for s in path.parts):
                continue
            if kind != b"blob" or mode == b"120000":
                raise ValueError(f"Select a tree without submodules or symbolic links: {path}")
            if path.suffix.lower() in SUFFIXES:
                entries[path] = (oid, int(size))
                if path.name == "__manifest__.py":
                    folders.add(path.parent)
                if len(entries) > MAX_FILES:
                    raise ValueError("Too many Git sources. Narrow the selected tree.")
    total = 0
    async with _git(root, "cat-file", "--batch") as proc:
        for path, (oid, size) in entries.items():
            if not folders.intersection(path.parents) and path.parts[-2:] != ("odoo", "release.py"):
                continue
            total += size
            if size > MAX_FILE_BYTES or total > MAX_BYTES:
                raise ValueError("Git baseline exceeds impact scan limits.")
            proc.stdin.write(oid + b"\n")
            await proc.stdin.drain()
            header = (await proc.stdout.readline()).split()
            if header != [oid, b"blob", str(size).encode()]:
                raise ValueError("Missing or inconsistent Git blob.")
            data = await proc.stdout.readexactly(size + 1)
            if data[-1:] != b"\n":
                raise ValueError("Truncated Git blob.")
            file = dest / path
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as out:
                out.write(data[:-1])
        proc.stdin.close()
    return commit


@contextmanager
def git_baseline(root, ref):
    root = root.expanduser().resolve()
    if not root.is_dir() or not root.name:
        raise ValueError("Select a local directory inside a Git checkout.")
    with TemporaryDirectory(prefix="odoo-impact-") as tmp:
        dest = Path(tmp) / root.name
        dest.mkdir()
        try:
            commit = asyncio.run(asyncio.wait_for(_export(root, ref, dest), timeout=90))
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError) as exc:
            raise ValueError("Git baseline incomplete. Use a smaller scope or --before.") from exc
        yield commit, dest


def compare_git(root, ref, version, **options):
    with git_baseline(root, ref) as (commit, dest):
        return {"base_commit": commit, **analyze_changes(root, dest, version, **options)}
