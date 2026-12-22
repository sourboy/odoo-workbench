"""Tests for production release bundle export (sizing profiles, security gate, CI/K8s, zero-sed)."""
from __future__ import annotations

import configparser
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from odoo_dev import bundle, bundle_templates, cli, deployment
from odoo_dev.operations import engine


def _make_addon(parent: Path, name: str, series: str = "19.0") -> Path:
    addon = parent / name
    addon.mkdir(parents=True, exist_ok=True)
    (addon / "__init__.py").write_text("from . import models\n", encoding="utf-8")
    (addon / "__manifest__.py").write_text(
        f"{{\n    'name': '{name}',\n    'version': '{series}.1.0.0',\n    'author': 'Odoo Dev',\n    'depends': ['base'],\n    'license': 'LGPL-3',\n}}\n",
        encoding="utf-8",
    )
    (addon / "models").mkdir(exist_ok=True)
    (addon / "models/__init__.py").write_text("", encoding="utf-8")
    (addon / "data").mkdir(exist_ok=True)
    (addon / "data/sequence.xml").write_text("<odoo/>\n", encoding="utf-8")
    return addon


def _load_entrypoint_module(code: str, tmp: Path):
    ep = tmp / "entrypoint.py"
    ep.write_text(code, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("bundle_entrypoint_test", ep)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ReleaseBundleTests(unittest.TestCase):
    def test_export_workspace_layout_excludes_secrets_and_validates_checksums(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "tienda_norte"
            custom = root / "addons/custom"
            oca = root / "addons/oca/server-tools"
            (root / "addons/shared").mkdir(parents=True)
            addon = _make_addon(custom, "sales_flow", "19.0")
            _make_addon(oca, "auditlog_demo", "19.0")
            # Sensitive / junk files that MUST NEVER be exported
            (root / ".env").write_text("SECRET_KEY=do_not_export\n", encoding="utf-8")
            (root / ".secrets").mkdir()
            (root / ".secrets/odoo_db").write_text("supersecret\n", encoding="utf-8")
            (addon / "__pycache__").mkdir()
            (addon / "__pycache__/junk.pyc").write_bytes(b"pyc")
            (addon / ".env.local").write_text("TOKEN=nope\n", encoding="utf-8")
            (addon / "backup.dump").write_bytes(b"dump")
            (root / "requirements.txt").write_text("pydantic==2.10.0\n", encoding="utf-8")

            out_dir = Path(raw) / "exports"
            result = bundle.export_bundle(root, "19", output=out_dir)

            self.assertTrue(result["ok"])
            self.assertEqual(result["status"], "exported")
            self.assertEqual(result["profile"], "docker")
            self.assertTrue(result["include_db"])
            self.assertEqual(result["addon_count"], 2)
            self.assertTrue(result["has_requirements"])
            self.assertTrue(result["security_gate"]["ok"])
            self.assertEqual(result["security_gate"]["addons_checked"], 2)

            archive = Path(result["archive"])
            env_file = Path(result["env_file"])
            self.assertTrue(archive.is_file())
            self.assertTrue(env_file.is_file())

            with tarfile.open(archive, "r:gz") as tar:
                members = {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}

            prefix = "tienda_norte-19.0-release/"
            rel_files = {k.removeprefix(prefix): v for k, v in members.items()}
            self.assertIn("Dockerfile", rel_files)
            self.assertIn("compose.prod.yaml", rel_files)
            self.assertIn("docker/entrypoint.py", rel_files)
            self.assertIn("etc/postgresql-docker.conf.example", rel_files)
            self.assertIn(".dockerignore", rel_files)
            self.assertIn(".env.production.example", rel_files)
            self.assertIn("deploy.sh", rel_files)
            self.assertIn("requirements.txt", rel_files)
            self.assertIn("RELEASE-MANIFEST.json", rel_files)
            self.assertIn("SHA256SUMS", rel_files)
            self.assertIn("addons/custom/sales_flow/__manifest__.py", rel_files)
            self.assertIn("addons/custom/sales_flow/data/sequence.xml", rel_files)
            self.assertIn("addons/oca/server-tools/auditlog_demo/__manifest__.py", rel_files)
            self.assertIn("addons/.addon-hashes.json", rel_files)
            # Optional extras not included by default
            self.assertNotIn("ci/audit-release.sh", rel_files)
            self.assertNotIn("k8s/deployment.yaml", rel_files)

            # Zero leaked junk or secrets
            for key in rel_files:
                self.assertNotIn("__pycache__", key)
                self.assertNotIn(".secrets", key)
                self.assertFalse(key.endswith(".pyc"))
                self.assertFalse(key.endswith(".dump"))
                self.assertNotEqual(key, ".env")
                self.assertNotIn(".env.local", key)

            # Dockerfile and Compose include hardening
            dockerfile = rel_files["Dockerfile"].decode("utf-8")
            self.assertNotIn("sed ", dockerfile)
            self.assertIn("USER odoo", dockerfile)
            self.assertIn("HEALTHCHECK", dockerfile)
            self.assertIn("chmod -R a-w /opt/odoo-addons", dockerfile)

            compose = rel_files["compose.prod.yaml"].decode("utf-8")
            self.assertIn("mem_limit:", compose)
            self.assertIn("pids_limit:", compose)
            self.assertIn("max-size:", compose)
            self.assertIn("/web/health", compose)

            # SHA256SUMS validates every packaged file
            for line in rel_files["SHA256SUMS"].decode("utf-8").splitlines():
                expected_sha, rel_path = line.split("  ", 1)
                self.assertEqual(hashlib.sha256(rel_files[rel_path]).hexdigest(), expected_sha)

    def test_cloud_and_bigdata_profiles_sizing_and_no_forced_clickhouse(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "erp_core"
            _make_addon(root / "addons/custom", "sales_ext", "19.0")
            out_dir = Path(raw) / "out"

            # Cloud profile: separated PostgreSQL, TLS require, no db service in compose
            res_cloud = bundle.export_bundle(
                root, "19", profile="cloud", cpus=4, ram_gb=8, pg_ram_gb=16, output=out_dir
            )
            self.assertEqual(res_cloud["profile"], "cloud")
            self.assertFalse(res_cloud["include_db"])
            self.assertEqual(res_cloud["sizing"]["odoo"]["db_sslmode"], "require")
            self.assertEqual(res_cloud["sizing"]["postgresql"]["shared_buffers"], "4096MB")
            with tarfile.open(res_cloud["archive"], "r:gz") as tar:
                names = tar.getnames()
                compose_cloud = tar.extractfile("erp_core-19.0-cloud-release/compose.prod.yaml").read().decode("utf-8")
                self.assertNotIn("\n  db:\n", compose_cloud)
                self.assertIn("ODOO_DB_SSLMODE: ${ODOO_DB_SSLMODE:-require}", compose_cloud)
                self.assertIn("erp_core-19.0-cloud-release/etc/postgresql-cloud.conf.example", names)

            # Big Data profile: higher timeouts, connection cap respected, ZERO ClickHouse forced
            res_big = bundle.export_bundle(
                root, "19", profile="bigdata", cpus=8, ram_gb=16, pg_ram_gb=32, output=out_dir
            )
            self.assertEqual(res_big["profile"], "bigdata")
            self.assertFalse(res_big["include_db"])
            o = res_big["sizing"]["odoo"]
            p = res_big["sizing"]["postgresql"]
            self.assertEqual(o["limit_time_cpu"], 300)
            self.assertEqual(o["limit_time_real"], 600)
            self.assertEqual(o["max_cron_threads"], 2)
            # Connection pool ceiling strictly <= 75% of PostgreSQL max_connections
            self.assertLessEqual((o["workers"] + o["max_cron_threads"] + 1) * o["db_maxconn"], int(p["max_connections"] * 0.75))
            with tarfile.open(res_big["archive"], "r:gz") as tar:
                compose_big = tar.extractfile("erp_core-19.0-bigdata-release/compose.prod.yaml").read().decode("utf-8")
                pg_big = tar.extractfile("erp_core-19.0-bigdata-release/etc/postgresql-bigdata.conf.example").read().decode("utf-8")
                self.assertNotIn("clickhouse", compose_big.lower())
                self.assertIn("pg_stat_statements", pg_big)

            # Big Data with --local-db includes db container in compose
            res_big_local = bundle.export_bundle(
                root, "19", profile="bigdata", cpus=8, ram_gb=16, local_db=True, dry_run=True
            )
            self.assertTrue(res_big_local["include_db"])

    def test_optional_ci_and_k8s_artifacts(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "k8s_app"
            _make_addon(root / "addons/custom", "portal_ext", "19.0")
            res = bundle.export_bundle(
                root, "19", profile="cloud", with_ci=True, with_k8s=True, output=Path(raw) / "out"
            )
            self.assertTrue(res["with_ci"])
            self.assertTrue(res["with_k8s"])
            with tarfile.open(res["archive"], "r:gz") as tar:
                members = {
                    m.name.removeprefix("k8s_app-19.0-cloud-release/"): tar.extractfile(m).read().decode("utf-8")
                    for m in tar.getmembers()
                    if m.isfile()
                }
            self.assertIn("ci/audit-release.sh", members)
            self.assertIn("ci/github-actions-release.yml", members)
            self.assertIn("ci/gitlab-ci.example.yml", members)
            self.assertIn("k8s/deployment.yaml", members)
            self.assertIn("k8s/configmap.yaml", members)
            self.assertIn("k8s/secret.example.yaml", members)
            self.assertIn("k8s/service.yaml", members)
            self.assertIn("k8s/networkpolicy.yaml", members)
            self.assertIn("readOnlyRootFilesystem: true", members["k8s/deployment.yaml"])
            self.assertIn("type: RuntimeDefault", members["k8s/deployment.yaml"])
            self.assertIn("trivy image", members["ci/audit-release.sh"])

    def test_security_gate_blocks_broken_addon_and_unpinned_requirements(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "bad_app"
            addon = _make_addon(root / "addons/custom", "broken_mod", "19.0")
            # Inject an insecure subprocess shell=True finding
            (addon / "models/bad.py").write_text(
                "import subprocess\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as ctx:
                bundle.export_bundle(root, "19", dry_run=True)
            self.assertIn("puerta de seguridad", str(ctx.exception).lower())

            # Can bypass only in non-strict draft mode; forbidden in strict mode
            draft = bundle.export_bundle(root, "19", skip_security_check=True, dry_run=True)
            self.assertTrue(draft["security_gate"]["skipped"])
            with self.assertRaises(ValueError):
                bundle.export_bundle(root, "19", skip_security_check=True, strict=True, dry_run=True)

            # Fix module, test unpinned requirements.txt
            (addon / "models/bad.py").unlink()
            (root / "requirements.txt").write_text("requests>=2.0\n", encoding="utf-8")
            digest = "a" * 64
            warn_res = bundle.export_bundle(root, "19", dry_run=True)
            self.assertTrue(any("sin versión fija" in w for w in warn_res["warnings"]))
            with self.assertRaises(ValueError):
                bundle.export_bundle(
                    root,
                    "19",
                    base_image=f"odoo:19.0@sha256:{digest}",
                    pg_image=f"postgres:17-alpine@sha256:{digest}",
                    strict=True,
                    dry_run=True,
                )

    def test_export_supports_mnt_and_capital_oca_existing_repo_layouts(self):
        with tempfile.TemporaryDirectory() as raw:
            fbo = Path(raw) / "fbo_repo"
            _make_addon(fbo / "mnt/addons-customize", "custom_lms", "19.0")
            _make_addon(fbo / "mnt/OCA", "web_responsive_demo", "19.0")
            res_fbo = bundle.export_bundle(fbo, "19", dry_run=True)
            self.assertEqual(res_fbo["addon_count"], 2)
            self.assertEqual(res_fbo["status"], "would_export")
            paths = {r["path"] for r in res_fbo["repositories"]}
            self.assertEqual(paths, {"mnt/addons-customize", "mnt/OCA"})

            clinica = Path(raw) / "clinica_repo"
            _make_addon(clinica / "addons/custom", "clinic_core", "19.0")
            _make_addon(clinica / "addons/OCA", "queue_demo", "19.0")
            _make_addon(clinica / "addons/odoo-apps", "theme_demo", "19.0")
            res_clinica = bundle.export_bundle(clinica, "19", dry_run=True)
            self.assertEqual(res_clinica["addon_count"], 3)

    def test_runtime_entrypoint_handles_special_chars_and_blocks_injection(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            ep = _load_entrypoint_module(bundle_templates.render_entrypoint_py(), tmp)
            sec_db = tmp / "odoo_db"
            sec_admin = tmp / "odoo_admin_passwd"
            tricky_db = r'p@ss/w&rd%100\quoted"end$var|pipe'
            tricky_admin = r"Adm!n%200/\&$#key"
            sec_db.write_text(tricky_db + "\n", encoding="utf-8")
            sec_admin.write_text(tricky_admin + "\n", encoding="utf-8")

            env = {
                "ODOO_DB_HOST": "pg.internal",
                "ODOO_DB_PORT": "5432",
                "ODOO_DB_USER": "odoo",
                "ODOO_DB_NAME": "erp_19_prod",
                "ODOO_DB_SSLMODE": "verify-full",
                "ODOO_DBFILTER": "^erp_19_prod$",
                "ODOO_WORKERS": "4",
                "ODOO_DB_MAXCONN": "16",
                "ODOO_PROXY_MODE": "true",
                "ODOO_DB_PASSWORD_FILE": str(sec_db),
                "ODOO_ADMIN_PASSWD_FILE": str(sec_admin),
                "ODOO_DB_REPLICA_HOST": "pg-ro.internal",
            }
            with patch.dict(os.environ, env, clear=False):
                rendered = ep.build_config()

            parser = configparser.ConfigParser()
            parser.read_string(rendered)
            self.assertEqual(parser.get("options", "db_password"), tricky_db)
            # admin_passwd must be hashed in PBKDF2-SHA512 (never plaintext in /tmp/odoo-runtime.conf!)
            admin_val = parser.get("options", "admin_passwd")
            self.assertTrue(admin_val.startswith("$pbkdf2-sha512$"), admin_val)
            self.assertNotIn(tricky_admin, rendered)
            self.assertEqual(parser.get("options", "db_sslmode"), "verify-full")
            self.assertEqual(parser.get("options", "db_replica_host"), "pg-ro.internal")
            self.assertEqual(parser.get("options", "workers"), "4")
            self.assertEqual(parser.get("options", "list_db"), "False")

            # Newline injection in secret must fail hard
            sec_db.write_text("ok\nlist_db = True\n", encoding="utf-8")
            with patch.dict(os.environ, env, clear=False):
                with self.assertRaises(SystemExit):
                    ep.build_config()

    def test_strict_mode_requires_digests_and_rejects_url_credentials(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "strict_app"
            _make_addon(root / "addons/custom", "core_ext", "19.0")

            with self.assertRaises(ValueError):
                bundle.export_bundle(root, "19", strict=True, dry_run=True)

            digest = "a" * 64
            ok_res = bundle.export_bundle(
                root,
                "19",
                base_image=f"odoo:19.0@sha256:{digest}",
                pg_image=f"postgres:17-alpine@sha256:{digest}",
                strict=True,
                dry_run=True,
            )
            self.assertTrue(ok_res["digest_pinned"])

            # Cloud profile in strict mode does not require pg_image digest (no db container)
            ok_cloud = bundle.export_bundle(
                root,
                "19",
                profile="cloud",
                base_image=f"odoo:19.0@sha256:{digest}",
                strict=True,
                dry_run=True,
            )
            self.assertTrue(ok_cloud["digest_pinned"])

            bad_url = "git+" + "https://" + "demo_user" + ":" + "demo_cred" + "@example.com/repo.git\n"
            (root / "requirements.txt").write_text(bad_url, encoding="utf-8")
            with self.assertRaises(ValueError):
                bundle.export_bundle(root, "19", dry_run=True)

    def test_compose_prod_passes_audit_compose_when_digests_pinned(self):
        digest_odoo = "1" * 64
        digest_pg = "2" * 64
        odoo_img = f"ghcr.io/example/demo-odoo:19.0@sha256:{digest_odoo}"
        pg_img = f"postgres:17-alpine@sha256:{digest_pg}"
        rendered = {
            "services": {
                "db": {
                    "image": pg_img,
                    "platform": "linux/amd64",
                    "environment": {"POSTGRES_PASSWORD_FILE": "/run/secrets/pg_admin"},
                    "security_opt": ["no-new-privileges:true"],
                    "volumes": [{"type": "volume", "source": "postgres-data", "target": "/var/lib/postgresql/data"}],
                },
                "odoo": {
                    "image": odoo_img,
                    "platform": "linux/amd64",
                    "user": "odoo",
                    "cap_drop": ["ALL"],
                    "security_opt": ["no-new-privileges:true"],
                    "read_only": True,
                    "environment": {
                        "ODOO_DB_HOST": "db",
                        "ODOO_DB_PORT": "5432",
                        "ODOO_DB_USER": "odoo",
                        "ODOO_DB_NAME": "demo_19_prod",
                        "ODOO_DB_SSLMODE": "prefer",
                        "ODOO_DBFILTER": "^demo_19_prod$",
                        "ODOO_PROXY_MODE": "true",
                        "ODOO_LIST_DB": "false",
                        "ODOO_WORKERS": "2",
                    },
                    "ports": [
                        {"host_ip": "127.0.0.1", "target": 8069, "published": "8069"},
                        {"host_ip": "127.0.0.1", "target": 8072, "published": "8072"},
                    ],
                    "volumes": [
                        {"type": "volume", "source": "odoo-data", "target": "/var/lib/odoo"},
                        {"type": "tmpfs", "target": "/tmp"},
                    ],
                },
            },
            "networks": {"odoo_internal": {"driver": "bridge"}},
            "volumes": {"postgres-data": {}, "odoo-data": {}},
            "secrets": {
                "pg_admin": {"file": "./.secrets/pg_admin"},
                "odoo_db": {"file": "./.secrets/odoo_db"},
                "odoo_admin_passwd": {"file": "./.secrets/odoo_admin_passwd"},
            },
        }
        report = deployment.check_compose(rendered, odoo_img, "odoo", "linux/amd64")
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["findings"], [])

    def test_engine_enforces_create_permission_and_cli_flags_work(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "perm_app"
            _make_addon(root / "addons/custom", "demo_mod", "19.0")
            with patch.dict(os.environ, {"ODOO_WORKBENCH_ROLE": "reader"}, clear=False):
                prev = engine.execute("release-export", root, "19", dry_run=True)
                self.assertEqual(prev["status"], "would_export")
                with self.assertRaises(PermissionError):
                    engine.execute("release-export", root, "19", dry_run=False)

            buf = io.StringIO()
            with redirect_stdout(buf):
                cli.main([
                    "stack", "export", str(root), "-v", "19",
                    "--profile", "bigdata", "--cpus", "8", "--ram-gb", "16",
                    "--with-ci", "--with-k8s", "--dry-run", "--json",
                ])
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["profile"], "bigdata")
            self.assertTrue(payload["with_ci"])
            self.assertTrue(payload["with_k8s"])
            self.assertEqual(payload["sizing"]["odoo"]["limit_time_cpu"], 300)

    def test_auto_detects_series_from_manifests_and_dockerfile_without_flag(self):
        with tempfile.TemporaryDirectory() as raw:
            # 1) Manifest consensus without any .odoo-dev-project.json
            proj19 = Path(raw) / "auto_19"
            _make_addon(proj19 / "addons/custom", "sales_auto", "19.0")
            res19 = bundle.export_bundle(proj19, dry_run=True)
            self.assertEqual(res19["series"], "19.0")

            # 2) Plain manifest version + Dockerfile fallback
            proj18 = Path(raw) / "auto_18"
            addon18 = proj18 / "addons/custom/plain_mod"
            addon18.mkdir(parents=True)
            (addon18 / "__init__.py").write_text("", encoding="utf-8")
            (addon18 / "__manifest__.py").write_text(
                "{'name': 'plain_mod', 'version': '1.0', 'author': 'Team', 'depends': ['base'], 'license': 'LGPL-3'}\n",
                encoding="utf-8",
            )
            (proj18 / "Dockerfile").write_text("FROM odoo:18.0\n", encoding="utf-8")
            res18 = bundle.export_bundle(proj18, dry_run=True)
            self.assertEqual(res18["series"], "18.0")

            # 3) Mixed series in manifests without explicit -v must raise clear ValueError
            mixed = Path(raw) / "mixed_series"
            _make_addon(mixed / "addons/custom", "mod_a", "18.0")
            _make_addon(mixed / "addons/custom", "mod_b", "19.0")
            with self.assertRaises(ValueError):
                bundle.export_bundle(mixed, dry_run=True)

    def test_multistage_dockerfile_isolates_builder_addons_and_runtime(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "multi_app"
            _make_addon(root / "addons/custom", "core_mod", "19.0")
            (root / "requirements.txt").write_text("pydantic==2.10.0\n", encoding="utf-8")
            out_dir = Path(raw) / "out_with_req"
            res = bundle.export_bundle(root, output=out_dir)

            with tarfile.open(res["archive"], "r:gz") as tar:
                df = tar.extractfile("multi_app-19.0-release/Dockerfile").read().decode("utf-8")

            self.assertIn("AS deps-builder", df)
            self.assertIn("AS addons-stage", df)
            self.assertIn("AS runtime", df)
            self.assertIn("COPY --from=deps-builder --chown=odoo:odoo /opt/odoo-deps /opt/odoo-deps", df)
            self.assertIn("COPY --from=addons-stage --chown=odoo:odoo /opt/odoo-addons /opt/odoo-addons", df)
            self.assertIn('PYTHONPATH="/opt/odoo-deps"', df)
            self.assertIn("STOPSIGNAL SIGTERM", df)
            self.assertIn("USER odoo", df)
            self.assertNotIn("sed ", df)

            # Without requirements.txt: still multi-stage (addons-stage -> runtime) without pip
            (root / "requirements.txt").unlink()
            res_no_req = bundle.export_bundle(root, output=Path(raw) / "out_no_req")
            with tarfile.open(res_no_req["archive"], "r:gz") as tar:
                df_no_req = tar.extractfile("multi_app-19.0-release/Dockerfile").read().decode("utf-8")
            self.assertNotIn("AS deps-builder", df_no_req)
            self.assertIn("AS addons-stage", df_no_req)
            self.assertIn("AS runtime", df_no_req)
            self.assertIn("COPY --from=addons-stage --chown=odoo:odoo /opt/odoo-addons /opt/odoo-addons", df_no_req)
            self.assertIn("STOPSIGNAL SIGTERM", df_no_req)

    def test_compose_and_env_parameterize_all_resources_for_redeploy(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "param_app"
            _make_addon(root / "addons/custom", "erp_mod", "19.0")
            res = bundle.export_bundle(
                root,
                profile="docker",
                cpus=4,
                ram_gb=8,
                db_name="clinica_prod",
                http_port=8079,
                output=Path(raw) / "out",
            )
            with tarfile.open(res["archive"], "r:gz") as tar:
                compose = tar.extractfile("param_app-19.0-release/compose.prod.yaml").read().decode("utf-8")
                env_txt = tar.extractfile("param_app-19.0-release/.env.production.example").read().decode("utf-8")
                deploy = tar.extractfile("param_app-19.0-release/deploy.sh").read().decode("utf-8")

            for var_name in (
                "ODOO_MEM_LIMIT",
                "ODOO_CPUS",
                "ODOO_PIDS_LIMIT",
                "PG_MEM_LIMIT",
                "PG_CPUS",
                "PG_PIDS_LIMIT",
                "PG_SHM_SIZE",
                "PG_SHARED_BUFFERS",
                "PG_WORK_MEM",
                "PG_EFFECTIVE_CACHE_SIZE",
                "PG_MAINTENANCE_WORK_MEM",
                "PG_MAX_CONNECTIONS",
                "PG_MAX_WAL_SIZE",
            ):
                self.assertIn(f"${{{var_name}:-", compose, f"{var_name} must be parameterized in compose.prod.yaml")
                self.assertIn(f"{var_name}=", env_txt, f"{var_name} must be defined in .env.production.example")

            self.assertIn("ODOO_DB_NAME=clinica_prod", env_txt)
            self.assertIn("ODOO_HTTP_PORT=8079", env_txt)
            self.assertIn("redeploy)", deploy)
            self.assertIn("--force-recreate", deploy)

    def test_interactive_wizard_saves_and_reuses_deploy_config_without_version_flag(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "wiz_app"
            _make_addon(root / "addons/custom", "shop_mod", "19.0")

            # Simulated interactive answers:
            # profile=cloud, cpus=6, ram=12, pg_ram=16, db_name=shop_prod, db_host=pg.internal,
            # http_port=8070, with_ci=s, with_k8s=n, save_config=s
            answers = "\n".join([
                "cloud",
                "6",
                "12",
                "16",
                "shop_prod",
                "pg.internal",
                "8070",
                "s",
                "n",
                "s",
            ]) + "\n"

            buf = io.StringIO()
            with patch("sys.stdin", io.StringIO(answers)):
                with redirect_stdout(buf):
                    cli.main(["stack", "export", str(root), "--interactive", "--dry-run", "--json"])
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["series"], "19.0")
            self.assertEqual(payload["profile"], "cloud")
            self.assertEqual(payload["sizing"]["host"]["cpus"], 6.0)
            self.assertEqual(payload["sizing"]["host"]["ram_gb"], 12.0)
            self.assertTrue(payload["with_ci"])
            self.assertFalse(payload["with_k8s"])
            self.assertEqual(payload["deploy_overrides"]["db_name"], "shop_prod")
            self.assertEqual(payload["deploy_overrides"]["db_host"], "pg.internal")
            self.assertEqual(payload["deploy_overrides"]["http_port"], 8070)

            cfg_file = root / bundle.DEPLOY_CONFIG_FILE
            self.assertTrue(cfg_file.is_file())
            saved = bundle.load_deploy_config(root)
            self.assertEqual(saved["profile"], "cloud")
            self.assertEqual(saved["db_name"], "shop_prod")

            # Subsequent non-interactive export reuses saved deploy config automatically
            reused = bundle.export_bundle(root, dry_run=True)
            self.assertEqual(reused["profile"], "cloud")
            self.assertEqual(reused["sizing"]["host"]["cpus"], 6.0)
            self.assertTrue(reused["with_ci"])

    def test_full_addon_hash_detects_python_change_without_manifest_bump(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "hash_app"
            addon = _make_addon(root / "addons/custom", "crm_auto", "19.0")
            (addon / "models/lead.py").write_text("VALUE = 1\n", encoding="utf-8")

            r1 = bundle.export_bundle(root, output=Path(raw) / "out1")
            with tarfile.open(r1["archive"], "r:gz") as tar:
                h1 = json.loads(tar.extractfile("hash_app-19.0-release/addons/.addon-hashes.json").read().decode("utf-8"))

            # Modify ONLY Python code — do NOT touch __manifest__.py!
            (addon / "models/lead.py").write_text("VALUE = 2\n", encoding="utf-8")
            r2 = bundle.export_bundle(root, output=Path(raw) / "out2")
            with tarfile.open(r2["archive"], "r:gz") as tar:
                h2 = json.loads(tar.extractfile("hash_app-19.0-release/addons/.addon-hashes.json").read().decode("utf-8"))

            self.assertIn("crm_auto", h1)
            self.assertNotEqual(h1["crm_auto"], h2["crm_auto"])

    def test_owasp_hardening_noexec_buildkit_and_auto_upgrade_selector(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "hardened_app"
            _make_addon(root / "addons/custom", "mod_a", "19.0")
            _make_addon(root / "addons/custom", "mod_b", "19.0")
            res = bundle.export_bundle(root, output=Path(raw) / "out")

            with tarfile.open(res["archive"], "r:gz") as tar:
                df = tar.extractfile("hardened_app-19.0-release/Dockerfile").read().decode("utf-8")
                compose = tar.extractfile("hardened_app-19.0-release/compose.prod.yaml").read().decode("utf-8")
                env_txt = tar.extractfile("hardened_app-19.0-release/.env.production.example").read().decode("utf-8")
                deploy = tar.extractfile("hardened_app-19.0-release/deploy.sh").read().decode("utf-8")
                ep_code = tar.extractfile("hardened_app-19.0-release/docker/entrypoint.py").read().decode("utf-8")

            self.assertTrue(df.startswith("# syntax=docker/dockerfile:1\n"))
            self.assertIn("/tmp:rw,nosuid,nodev,noexec,size=64m", compose)
            self.assertIn("ODOO_AUTO_UPGRADE=true", env_txt)
            self.assertIn("--pull", deploy)

            # Test pure auto-upgrade selection logic directly in entrypoint module:
            # mod_a: installed + hash changed -> MUST upgrade
            # mod_b: installed + hash unchanged -> MUST NOT upgrade
            # mod_c: NOT installed + new hash -> MUST NOT install/upgrade blindly
            ep = _load_entrypoint_module(ep_code, Path(raw))
            current = {"mod_a": "sha_new_a", "mod_b": "sha_b", "mod_c": "sha_new_c"}
            saved = {"mod_a": "sha_old_a", "mod_b": "sha_b"}
            installed = {"base", "mod_a", "mod_b"}
            self.assertEqual(ep.select_modules_to_upgrade(current, saved, installed), ["mod_a"])
            # First run (saved is None): baseline only unless on_first_run=True
            self.assertEqual(ep.select_modules_to_upgrade(current, None, installed, on_first_run=False), [])
            self.assertEqual(ep.select_modules_to_upgrade(current, None, installed, on_first_run=True), ["mod_a", "mod_b"])
            # Manual CLI -i / -u / --stop-after-init / shell must skip auto-upgrade
            self.assertTrue(ep.should_skip_auto_upgrade(["-i", "base", "--stop-after-init"]))
            self.assertTrue(ep.should_skip_auto_upgrade(["-u", "mod_a"]))
            self.assertTrue(ep.should_skip_auto_upgrade(["shell"]))
            self.assertFalse(ep.should_skip_auto_upgrade([]))


if __name__ == "__main__":
    unittest.main()
