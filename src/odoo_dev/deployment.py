"""Static policy for rendered Linux Compose projects behind an external proxy.

Read JSON through stdin only. Never echo configuration, environment or mount paths.
The caller must still verify images, runtime and Odoo authorization in CI.
"""
import argparse
import json
import re
import sys

IMAGE = re.compile(r"[a-z0-9][a-z0-9._:/-]*(?::[A-Za-z0-9_.-]+)?@sha256:[a-f0-9]{64}")
SECRET = re.compile(r"(?:^|_)(?:PASS|PASSWORD|PGPASSWORD|PASSWD|TOKEN|SECRET|PRIVATE_KEY|API_?KEY)$", re.I)


def check_compose(config: dict, expected_image: str, service: str, platform: str) -> dict:
    services = config.get("services")
    if not isinstance(services, dict) or service not in services:
        raise ValueError("Missing Odoo service")
    if not IMAGE.fullmatch(expected_image) or not re.fullmatch(r"linux/[a-z0-9_]+(?:/v[0-9]+)?", platform):
        raise ValueError("Expected an image digest and a Linux platform")
    findings = []
    images = set()
    if any(volume.get("driver_opts") for volume in config.get("volumes", {}).values()):
        findings.append("volumes.driver_opts")
    if any(net.get("driver") == "host" or net.get("name") == "host"
           for net in config.get("networks", {}).values()):
        findings.append("networks.host")
    for section in ("configs", "secrets"):
        if any(item.get("file", "").endswith(".sock") for item in config.get(section, {}).values()):
            findings.append(f"{section}.socket")
    for name, spec in services.items():
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", name) or not isinstance(spec, dict):
            raise ValueError("Invalid service")

        def reject(rule):
            findings.append(f"{name}.{rule}")

        image = spec.get("image", "")
        if not IMAGE.fullmatch(image):
            reject("image_digest")
        else:
            images.add(image)
        if spec.get("platform", platform) != platform:
            reject("platform_mismatch")
        for key in ("build", "privileged", "devices", "device_cgroup_rules", "volumes_from",
                    "cap_add", "use_api_socket", "post_start", "pre_stop", "develop"):
            if spec.get(key):
                reject(key)
        for key in ("network_mode", "ipc", "pid", "userns_mode", "uts", "cgroup"):
            mode = spec.get(key, "")
            if mode == "host" or mode.startswith(("container:", "service:")):
                reject(key)
        options = {opt.lower().replace("=", ":") for opt in spec.get("security_opt", [])}
        if not options.intersection({"no-new-privileges", "no-new-privileges:true"}):
            reject("no_new_privileges")
        if any("unconfined" in opt or opt == "label:disable"
               or (opt.startswith("no-new-privileges:") and opt != "no-new-privileges:true")
               for opt in options):
            reject("security_opt")
        # This profile requires baked addons, volumes, configs and file secrets.
        if any(mount.get("type") not in {"volume", "tmpfs"} for mount in spec.get("volumes", [])):
            reject("host_mount")
        env = spec.get("environment", {})
        if not isinstance(env, dict):
            raise ValueError("Expected expanded environment")
        if "DOCKER_HOST" in env or any(SECRET.search(key) for key in env):
            reject("sensitive_environment")
        if any(name != service or port.get("host_ip") not in {"127.0.0.1", "::1"}
               or port.get("target") not in {8069, 8072} for port in spec.get("ports", [])):
            reject("published_ports")
        if name == service and image != expected_image:
            reject("candidate_mismatch")
        if name == service or image == expected_image:
            user = str(spec.get("user", "")).split(":")[0]
            if not re.fullmatch(r"[a-z_][a-z0-9_-]*|[1-9][0-9]*", user) or user == "root":
                reject("non_root_user")
            if "ALL" not in spec.get("cap_drop", []):
                reject("cap_drop_all")
            if spec.get("read_only") is not True:
                reject("read_only")
    return {"scope": "compose-static", "ok": not findings, "findings": findings,
            "platform": platform, "images": sorted(images) if not findings else []}


def configure(parser):
    parser.add_argument("--image", required=True, help="Imagen esperada con repositorio y digest SHA-256.")
    parser.add_argument("--odoo-service", default="odoo")
    parser.add_argument("--platform", required=True, help="Plataforma de destino, por ejemplo linux/amd64.")


def main(args):
    parser = argparse.ArgumentParser(prog="odoo-dev audit-compose", allow_abbrev=False)
    configure(parser)
    return run(parser.parse_args(args), parser)


def read_report(options):
    return check_compose(json.load(sys.stdin), options.image, options.odoo_service, options.platform)


def run(options, parser):
    try:
        report = read_report(options)
    except (ValueError, TypeError, AttributeError, RecursionError):
        parser.error("Invalid Compose JSON, service, expected digest or platform. Use docker compose config --format json.")
    print(json.dumps(report))
    raise SystemExit(0 if report["ok"] else 1)
