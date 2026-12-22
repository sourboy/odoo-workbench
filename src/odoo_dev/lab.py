"""Opt-in integration checks for trusted addons in disposable local Docker resources."""
from contextlib import ExitStack
from pathlib import Path
import re
import secrets
import shutil
from tempfile import TemporaryDirectory
import time

from .guidance import major_version
from .project import MODULE, manifest, review_project


def _extract_error_highlights(log: str, limit: int = 5) -> list[str]:
    """Extract concise, sanitized Odoo failure lines without leaking secrets or raw full logs."""
    patterns = (
        r"(?:odoo\.tools\.convert\.ParseError|ParseError|ValidationError|UserError|AccessError|AssertionError|KeyError|ValueError|AttributeError|ProgrammingError|ImportError|SyntaxError):.*",
        r"Field ['\"][^'\"]+['\"] does not exist.*",
        r"View error context:.*",
        r"(?:FAIL|ERROR): [\w.]+\.test_\w+.*",
        r"CRITICAL\s+\S+\s+.*",
    )
    combined = re.compile("|".join(patterns))
    seen: set[str] = set()
    highlights: list[str] = []
    for raw_line in log.splitlines():
        line = re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", raw_line).strip()
        if not line:
            continue
        match = combined.search(line)
        if not match:
            continue
        snippet = re.sub(r"\s+", " ", match.group(0))[:220]
        if snippet not in seen:
            seen.add(snippet)
            highlights.append(snippet)
            if len(highlights) >= limit:
                break
    return highlights


def outcome(log: str, status: int, series: str) -> dict:
    """Unknown log formats and zero discovered tests fail closed."""
    runs = re.findall(r"(\d+) failed, (\d+) error\(s\) of (\d+) tests?\b", log)
    versions = set(re.findall(r"Odoo version (\d+\.\d+)\b", log))
    observed = next(iter(versions)) if len(versions) == 1 else None
    errors = bool(re.search(r"\b(?:ERROR|CRITICAL|FAIL)(?:\s|:|$)", log))
    failed_tests = sorted(set(re.findall(r"\b(?:FAIL|ERROR): ([\w.]+\.test_\w+)\b", log)))
    passed = bool(status == 0 and not errors and not failed_tests and observed == series and runs
                  and all(int(failed) == int(err) == 0 and int(total) > 0 for failed, err, total in runs))
    info = {"ok": passed, "exit_code": status, "observed_series": observed,
            "tests": int(runs[-1][2]) if runs else None, "errors_in_log": errors,
            "failed_tests": failed_tests}
    if not passed:
        highlights = _extract_error_highlights(log)
        if highlights:
            info["error_summary"] = highlights
    return info


def _copy_addon(source, target):
    # Never mount a workspace, symlink, VCS checkout or dotfile in the runner.
    def exclude(folder, names):
        skip = set()
        for name in names:
            file = Path(folder) / name
            if name.startswith(".") or name in {"__pycache__", "node_modules", "venv"}:
                skip.add(name)
            elif file.is_symlink() or not (file.is_file() or file.is_dir()):
                raise ValueError("The test snapshot accepts regular files and directories only.")
        return skip

    shutil.copytree(source, target, ignore=exclude)


def test_addon(path: Path, version: str, dependencies, *, run=False, coinstall=()):
    series = f"{major_version(version)}.0"
    paths = [p.expanduser().resolve() for p in (path, *dependencies)]
    names = [p.name for p in paths]
    if len(names) != len(set(names)) or not all(MODULE.fullmatch(n) for n in names):
        raise ValueError("Provide unique addon directories with valid technical names.")
    if not set(coinstall).issubset(names[1:]):
        raise ValueError("Co-installed addons must be among the local dependencies.")
    for addon in paths:
        meta = manifest(addon / "__manifest__.py")
        if not meta["installable"] or meta["series_hint"] not in (None, series):
            raise ValueError(f"Check installable flag and target version for {addon.name}.")
    result = {"addon": names[0], "dependencies": names[1:], "series": series,
              "images": [f"odoo:{series}", "postgres:17-alpine"], "runtime_validation": "not-run",
              "stages": ["install", "upgrade"], "release_status": "requires_project_validation"}
    if coinstall:
        result["coinstall"] = list(coinstall)
    if not run:
        return result
    try:
        import docker
    except ModuleNotFoundError as exc:
        raise ValueError("Install the optional lab extra to run Docker tests.") from exc
    result.update(ok=False, runtime_validation="failed", results=[])
    with TemporaryDirectory(prefix="odoo-dev-") as folder:
        workspace = Path(folder).resolve()
        addons = workspace / "addons"
        for addon in paths:
            _copy_addon(addon, addons / addon.name)
        checks = review_project(addons, series)
        if not checks["ok"]:
            return {**result, "runtime_validation": "not-run", "static_review": checks}
        try:
            with ExitStack() as cleanup:
                socket = next((path for path in (Path("/var/run/docker.sock"),
                               Path.home() / ".docker/run/docker.sock") if path.is_socket()), None)
                if socket is None:
                    raise ValueError("Local Docker socket unavailable.")
                client = docker.DockerClient(base_url=f"unix://{socket}", timeout=30)
                cleanup.callback(client.close)
                _run(client, cleanup, workspace, result)
        except docker.errors.ImageNotFound:
            result["error"] = "Missing local image. Verify the requested tags before running. No automatic pull."
        except (docker.errors.DockerException, OSError) as exc:
            result["error"] = f"Docker operation failed ({type(exc).__name__}). Check the local engine and cleanup."
        if "error" in result:
            result.update(ok=False, runtime_validation="failed")
    return result


def _run(client, cleanup, workspace, result):
    prefix = "odoo-dev-" + secrets.token_hex(8)
    result["lab_id"] = prefix
    images = [client.images.get(tag) for tag in result["images"]]
    result["image_ids"] = [image.id for image in images]
    network = client.networks.create(prefix, driver="bridge", internal=True)
    cleanup.callback(network.remove)
    data = client.volumes.create(name=prefix + "-data")
    cleanup.callback(data.remove)
    app_mount_path = "/run/secrets/odoo_db"
    admin_mount_path = "/run/secrets/pg_admin"
    password = workspace / "odoo_db"
    password.write_text(secrets.token_hex(24))
    admin = workspace / "pg_admin"
    admin.write_text(secrets.token_hex(24))
    init = workspace / "10-odoo.sql"
    init.write_text(
        f"\\set app_password `cat {app_mount_path}`\n"
        "CREATE ROLE odoo LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';\n"
        "CREATE DATABASE odoo_test OWNER odoo;\n"
    )
    for file in (password, admin, init):
        file.chmod(0o444)

    common = dict(network=network.name, security_opt=["no-new-privileges:true"],
                  pids_limit=256, mem_limit="2g", labels={"odoo-dev.lab": prefix})
    credentials = {str(password): {"bind": app_mount_path, "mode": "ro"}}
    db = client.containers.create(
        images[1], name=prefix + "-db", environment={"POSTGRES_PASSWORD_FILE": admin_mount_path},
        volumes={**credentials, str(admin): {"bind": admin_mount_path, "mode": "ro"},
                 str(init): {"bind": "/docker-entrypoint-initdb.d/10-odoo.sql", "mode": "ro"}},
        **common,
    )
    cleanup.callback(db.remove, force=True, v=True)
    db.start()
    for attempt in range(60):
        if db.exec_run(["pg_isready", "-h", "127.0.0.1", "-U", "odoo", "-d", "odoo_test"]).exit_code == 0:
            break
        time.sleep(1)
    else:
        result["error"] = "Temporary PostgreSQL did not become ready."
        return
    for stage, flag in (("install", "-i"), ("upgrade", "-u")):
        addon = result["addon"]
        modules = ",".join([addon, *result.get("coinstall", [])])
        app = client.containers.create(
            images[0], name=prefix + "-" + stage, user="odoo", cap_drop=["ALL"], read_only=True,
            tmpfs={"/run/odoo-tmp": "rw,nosuid,nodev,mode=1777"},
            environment={"HOST": db.name, "USER": "odoo", "PASSWORD_FILE": app_mount_path,
                         "TMPDIR": "/run/odoo-tmp"},
            volumes={**credentials, str(workspace / "addons"): {"bind": "/mnt/extra-addons", "mode": "ro"},
                     data.name: {"bind": "/var/lib/odoo", "mode": "rw"}},
            command=["odoo", "-d", "odoo_test", flag, modules, "--without-demo=all", "--stop-after-init",
                     "--test-enable", "--test-tags", "/" + addon], **common,
        )
        cleanup.callback(app.remove, force=True, v=True)
        app.start()
        status = app.wait(timeout=300)["StatusCode"]
        log = app.logs(tail=10000).decode("utf-8", "replace")
        check = outcome(log, status, result["series"])
        result["results"].append({"stage": stage, **check})
        if not check["ok"]:
            detail = (check.get("error_summary") or [""])[0]
            base_msg = f"{stage} failed or did not prove positive test discovery on the expected series."
            result["error"] = f"{base_msg} Cause: {detail}" if detail else base_msg
            return
    result.update(ok=True, runtime_validation="passed")
