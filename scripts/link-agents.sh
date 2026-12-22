#!/usr/bin/env bash
# Link the editable installation to the user's CLI and agent skills directories.
# Refuse to replace a user's existing file, directory, or unrelated symlink.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
binary="$root/.venv/bin/odoo-dev"
skill="$root/src/odoo_dev/odoo-dev"
test -x "$binary" && test -r "$skill/SKILL.md" || {
  echo 'Create the editable environment first. See README.md.' >&2
  exit 1
}
link_if_free() {
  local source="$1" destination="$2"
  if [[ -L "$destination" && "$(readlink "$destination")" == "$source" ]]; then
    return
  fi
  if [[ -e "$destination" || -L "$destination" ]]; then
    echo "Existing destination unchanged: $destination" >&2
    exit 1
  fi
  mkdir -p "$(dirname "$destination")"
  ln -s "$source" "$destination"
}
link_if_free "$binary" "$HOME/.local/bin/odoo-dev"
if [[ -x "$root/.venv/bin/odoo-workbench" ]]; then
  link_if_free "$root/.venv/bin/odoo-workbench" "$HOME/.local/bin/odoo-workbench"
fi
link_if_free "$skill" "$HOME/.agents/skills/odoo-dev"
for agent in .claude .copilot; do
  if [[ -d "$HOME/$agent" ]]; then
    link_if_free "$skill" "$HOME/$agent/skills/odoo-dev"
  fi
done
