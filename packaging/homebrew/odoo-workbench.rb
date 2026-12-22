# Plantilla oficial de fórmula Homebrew para publicar en sourboy/homebrew-tap
# (Archivo destino en el tap: Formula/odoo-workbench.rb)
#
# Instalación para usuarios macOS/Linux tras publicar el tag v0.1.0:
#   brew install sourboy/tap/odoo-workbench
#
# Antes de copiarla al repo sourboy/homebrew-tap:
#   1. Crea el release v0.1.0 en GitHub con el tarball fuente.
#   2. Sustituye url y sha256 por los del release real.
#   3. Ejecuta `brew audit --strict --online sourboy/tap/odoo-workbench`.
class OdooWorkbench < Formula
  include Language::Python::Virtualenv

  desc "Centro de trabajo integral para Odoo 15-20 (TUI, CLI, Panel Owl 3, MCP y exportador)"
  homepage "https://github.com/sourboy/odoo-workbench"
  url "https://github.com/sourboy/odoo-workbench/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "REPLACE_WITH_RELEASE_TARBALL_SHA256"
  license any_of: ["AGPL-3.0-only", :cannot_represent]

  depends_on "python@3.13"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "0.1.0", shell_output("#{bin}/odoo-workbench --version")
  end
end
