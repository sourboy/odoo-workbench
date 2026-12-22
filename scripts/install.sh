#!/usr/bin/env bash
# Instalador en un solo comando para Odoo Workbench (macOS y Linux).
# Uso:
#   curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash
#   curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash -s -- --full
#   curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash -s -- --ssh --full
#
# Opciones:
#   --full          Instala también los extras opcionales [mcp,lab] (MCP + laboratorio Docker)
#   --ssh           Usa SSH (git+ssh://git@github.com/sourboy/odoo-workbench.git) para repos privados
#   --ref REF       Rama, tag o commit SHA (por defecto: main)
#   --link-agents   Instala además la skill breve en los asistentes IA detectados
#   --uninstall     Desinstala Odoo Workbench y limpia los enlaces locales
set -euo pipefail

REPO_SLUG="sourboy/odoo-workbench"
PKG_NAME="odoo-dev-toolkit"
INSTALL_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/odoo-workbench"
BIN_DIR="$HOME/.local/bin"

FULL=0
USE_SSH=0
REF="main"
LINK_AGENTS=0
UNINSTALL=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --full) FULL=1 ;;
    --ssh) USE_SSH=1 ;;
    --ref)
      shift
      [ "$#" -gt 0 ] || { echo "Error: --ref requiere un valor (tag, rama o SHA)." >&2; exit 2; }
      REF="$1"
      ;;
    --link-agents) LINK_AGENTS=1 ;;
    --uninstall) UNINSTALL=1 ;;
    -h|--help)
      cat <<'EOF'
Instalador en un solo comando para Odoo Workbench (macOS y Linux).

Uso:
  curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash
  curl -fsSL https://raw.githubusercontent.com/sourboy/odoo-workbench/main/scripts/install.sh | bash -s -- --full --link-agents

Opciones:
  --full          Instala también los extras opcionales [mcp,lab] (MCP + laboratorio Docker)
  --ssh           Usa SSH (git+ssh://git@github.com/sourboy/odoo-workbench.git) para repos privados
  --ref REF       Rama, tag o commit SHA (por defecto: main)
  --link-agents   Instala además la skill breve en los asistentes IA detectados
  --uninstall     Desinstala Odoo Workbench y limpia los enlaces locales
EOF
      exit 0
      ;;
    *)
      echo "Opción desconocida: $1 (usa --help)." >&2
      exit 2
      ;;
  esac
  shift
done

say() { printf '\033[1;35m[odoo-workbench]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[odoo-workbench]\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31m[odoo-workbench]\033[0m %s\n' "$*" >&2; exit 1; }

if [ "$UNINSTALL" -eq 1 ]; then
  if command -v uv >/dev/null 2>&1; then
    uv tool uninstall "$PKG_NAME" >/dev/null 2>&1 || true
  fi
  if command -v pipx >/dev/null 2>&1; then
    pipx uninstall "$PKG_NAME" >/dev/null 2>&1 || true
  fi
  for cmd in odoo-workbench odoo-dev odoo-dev-toolkit odoo-skills-mcp; do
    if [ -L "$BIN_DIR/$cmd" ]; then
      rm -f "$BIN_DIR/$cmd"
    fi
  done
  rm -rf "$INSTALL_ROOT"
  say "Odoo Workbench desinstalado limpiamente."
  exit 0
fi

if [ "$USE_SSH" -eq 1 ]; then
  REPO_URL="git+ssh://git@github.com/${REPO_SLUG}.git@${REF}"
else
  REPO_URL="git+https://github.com/${REPO_SLUG}.git@${REF}"
fi

if [ "$FULL" -eq 1 ]; then
  SPEC="${PKG_NAME}[mcp,lab] @ ${REPO_URL}"
else
  SPEC="${REPO_URL}"
fi

install_with_venv() {
  command -v python3 >/dev/null 2>&1 || die "Necesitas Python 3.10+ (o instalar uv: https://docs.astral.sh/uv/)."
  python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' \
    || die "Python 3.10 o superior es obligatorio."

  say "Creando entorno aislado en $INSTALL_ROOT/venv..."
  umask 077
  mkdir -p "$INSTALL_ROOT" "$BIN_DIR"
  python3 -m venv "$INSTALL_ROOT/venv"
  "$INSTALL_ROOT/venv/bin/python" -m pip install --quiet --upgrade pip
  "$INSTALL_ROOT/venv/bin/python" -m pip install --upgrade "$SPEC"

  for cmd in odoo-workbench odoo-dev odoo-dev-toolkit odoo-skills-mcp; do
    if [ -x "$INSTALL_ROOT/venv/bin/$cmd" ]; then
      ln -sf "$INSTALL_ROOT/venv/bin/$cmd" "$BIN_DIR/$cmd"
    fi
  done
}

if command -v uv >/dev/null 2>&1; then
  say "Instalando con uv tool ($SPEC)..."
  uv tool install --upgrade --force "$SPEC"
elif command -v pipx >/dev/null 2>&1; then
  say "Instalando con pipx ($SPEC)..."
  pipx install --force "$SPEC"
else
  install_with_venv
fi

if ! command -v odoo-workbench >/dev/null 2>&1; then
  export PATH="$BIN_DIR:$PATH"
  if ! command -v odoo-workbench >/dev/null 2>&1; then
    warn "No se encontró 'odoo-workbench' en tu PATH actual."
    warn "Añade esta línea a tu ~/.zshrc o ~/.bashrc y abre una terminal nueva:"
    printf '  export PATH="$HOME/.local/bin:$PATH"\n' >&2
  fi
fi

if command -v odoo-workbench >/dev/null 2>&1; then
  say "Instalado: $(odoo-workbench --version)"
  if [ "$LINK_AGENTS" -eq 1 ]; then
    say "Instalando skill breve en asistentes IA detectados..."
    odoo-workbench install --detected --yes || true
  fi
  say "Listo. Ejecuta 'odoo-workbench' para abrir el centro de trabajo."
fi
