#!/usr/bin/env bash
# Input: docker compose config --format json. Never print the rendered configuration.
# Run on a trusted CI runner using a read-only registry identity, without Docker socket.
set -euo pipefail
umask 077
report=$(odoo-dev audit-compose "$@") || {
  printf '%s\n' "$report" >&2
  exit 1
}
platform=$(jq -er 'select(.ok == true) | .platform' <<< "$report")
images=$(jq -er '.images[]' <<< "$report")
test -n "$images"

# Keep scanner settings and temporary reports out of the application checkout.
temp=$(mktemp -d)
temp=$(cd "$temp" && pwd)
trap 'rm -f "$temp/scan.json"; rmdir "$temp"' EXIT
cd "$temp"
trivy image --disable-telemetry --download-db-only --no-progress
trivy version --format json | jq -e '
  .VulnerabilityDB.NextUpdate | sub("\\.[0-9]+Z$";"Z") | fromdateiso8601 > now
' >/dev/null
while IFS= read -r image; do
  printf 'Audit %s (%s)\n' "$image" "$platform"
  : > scan.json
  trivy image --disable-telemetry --image-src remote --platform "$platform" --no-progress \
    --scanners vuln,secret --ignorefile /dev/null --secret-config '' --exit-on-eol 1 \
    --list-all-pkgs --format json --output scan.json "$image"
  # Reject missing OS coverage and all secrets, including low-severity secrets.
  # Emit advisory IDs and package versions only. Never upload the raw report.
  jq -e '
    {inventory: any(.Results[]; .Class == "os-pkgs" and (.Packages | length > 0)),
     secrets: [.Results[].Secrets[]?] | length,
     blocking: [.Results[].Vulnerabilities[]?
       | select(.Severity == "HIGH" or .Severity == "CRITICAL")
       | {VulnerabilityID, PkgName, InstalledVersion, FixedVersion, Severity}]}
    | ., (.inventory and .secrets == 0 and (.blocking | length == 0))
  ' scan.json
done <<< "$images"
