# ── Odoo Dev ──────────────────────────────────────────────
# Usage: make <target>
# Requires: source .venv/bin/activate  (or use the full venv path)

PYTHON  = python
MCP_DEV = .venv/bin/mcp
DIST    = dist/

.PHONY: help install install-mcp install-lab install-dev native test validate privacy audit inspect build publish-test publish clean

help:
	@echo ""
	@echo "  make install        Install the CLI and choose agent skills"
	@echo "  make install-mcp    Add the optional MCP adapter"
	@echo "  make install-lab    Add the optional Docker lab"
	@echo "  make install-dev    Add maintainer tools"
	@echo "  make native         Build the application for this OS"
	@echo "  make test           Run regression tests"
	@echo "  make validate       Validate skill catalog and evidence"
	@echo "  make privacy      Check files for private data before sharing"
	@echo "  make audit          Audit secrets, uv.lock and Python (requires Trivy and uv)"
	@echo "  make inspect        Launch MCP Inspector"
	@echo "  make build          Build wheel + sdist in dist/"
	@echo "  make publish-test   Upload to TestPyPI  (needs TEST_PYPI_TOKEN env var)"
	@echo "  make publish        Explain the protected PyPI release workflow"
	@echo "  make clean          Remove dist/ and build artifacts"
	@echo ""

install:
	uv sync --locked --inexact
	uv run --no-sync odoo-dev install

install-mcp:
	uv sync --locked --inexact --extra mcp

install-lab:
	uv sync --locked --inexact --extra lab

install-dev:
	uv sync --locked --inexact --extra dev --group ci

native:
	uv run --locked --inexact --group bundle python scripts/build_native.py

test:
	$(PYTHON) -m unittest discover -s tests -v

validate:
	$(PYTHON) -m odoo_dev.validate

privacy:
	python3 scripts/privacy.py

audit:
	UV_PROJECT_ENVIRONMENT=.venv-ci bash scripts/audit.sh

inspect:
	$(MCP_DEV) dev server.py

build:
	uv run --locked --inexact --extra dev python -m build --outdir dist/packages
	@echo ""
	@echo "Built:"
	@ls -lh $(DIST)

publish-test: audit test validate build
	@test -n "$$TEST_PYPI_TOKEN" || (echo "Set TEST_PYPI_TOKEN env var first" && exit 1)
	@TWINE_USERNAME=__token__ TWINE_PASSWORD="$$TEST_PYPI_TOKEN" \
		$(PYTHON) -m twine upload --repository testpypi $(DIST)packages/*

publish:
	@echo "Production publishing requires an audited v<version> tag and the protected pypi environment. See README.md."
	@exit 1

clean:
	rm -rf $(DIST) build/ src/*.egg-info src/odoo_skills_mcp/skills/
