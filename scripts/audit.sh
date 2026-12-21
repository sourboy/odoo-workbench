#!/usr/bin/env bash
# Repository audit. Run from the checkout root on an isolated runner.
set -euo pipefail
test -s uv.lock
test -s pyproject.toml
python3 scripts/privacy.py --patterns-only
common=(--disable-telemetry --ignorefile /dev/null --secret-config '' --skip-dirs .git
        --skip-dirs .venv --skip-dirs .venv-ci --skip-dirs dist --skip-dirs build)

# Never print source excerpts or upload a raw secrets report.
if ! trivy fs "${common[@]}" --scanners secret --exit-code 1 --output /dev/null .; then
  echo 'Blocked: secret detected or secrets scan failed. Review privately.' >&2
  exit 1
fi

# A scanner that recognized no lockfile must not produce a green check.
trivy fs "${common[@]}" --scanners vuln --include-dev-deps --list-all-pkgs \
  --format json --severity HIGH,CRITICAL --exit-code 1 . |
  python3 -c '
import json, sys
results = json.load(sys.stdin)["Results"]
for result in results:
    for issue in result.get("Vulnerabilities", []):
        print(issue["Severity"], issue["VulnerabilityID"], issue["PkgName"], issue["InstalledVersion"])
packages = {p["Name"] for r in results if r["Target"] == "uv.lock" and r["Type"] == "uv" for p in r["Packages"]}
if not {"defusedxml", "docker", "mcp", "bandit", "hatchling"} <= packages:
    sys.exit("Blocked: incomplete dependency inventory")
print(f"uv.lock: {len(packages)} distinct packages checked")
'
trivy version --format json | python3 -c '
from datetime import datetime, timezone
import json, sys
expiry = json.load(sys.stdin)["VulnerabilityDB"]["NextUpdate"]
if datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
    sys.exit("Blocked: vulnerability database is stale")
'
uv sync --locked --no-install-project --extra dev --group ci --python 3.12
"$UV_PROJECT_ENVIRONMENT/bin/bandit" -q --ignore-nosec -r src skills server.py
