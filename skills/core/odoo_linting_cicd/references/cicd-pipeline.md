# Pipeline CI/CD recomendado para repositorios de addons Odoo

Esta guía traduce las reglas de [security-gates.md](security-gates.md) y
[deployment-security.md](../../../devops/odoo_infrastructure/references/deployment-security.md)
en un pipeline reproducible por etapas. Adapta series, ramas y runner al stack
real de tu equipo; nunca promuevas una imagen o módulo sin las pruebas reales.

## Las 4 etapas obligatorias

| Etapa | Disparador | Controles clave | Condición de bloqueo |
| :--- | :--- | :--- | :--- |
| **1. Calidad y seguridad estática (PR)** | `pull_request` | `odoo-dev validate-addon`, `odoo-dev security --strict`, `odoo-dev preflight --base`, escaneo de secretos (Trivy / Gitleaks). | Cualquier error de sintaxis, ACL global de escritura, SQL interpolado, `eval`/`shell=True` o secreto detectado. |
| **2. Pruebas reales en Odoo** | `pull_request` / `main` | PostgreSQL 17 desechable, instalación limpia (`-i`), ejecución de `--test-enable --test-tags /addon` y ensayo de actualización (`-u`). | Cero pruebas ejecutadas, fallo de instalación/upgrade o fuga entre usuarios/compañías. |
| **3. Auditoría Docker y seguridad dinámica** | `main` / tag candidato | Construcción con digest inmutable (`@sha256:...`), `docker compose config --format json \| bash audit-release.sh` (`odoo-dev audit-compose` + Trivy por plataforma) y validación dinámica en staging aislado (enfoque Strix: probar rutas, permisos y denegaciones reales). | Vulnerabilidad `HIGH`/`CRITICAL`, cualquier secreto en imagen, etiqueta mutable, `root`/`privileged`/bind mount en Compose o base Trivy vencida. |
| **4. Entrega protegida (`gate`)** | Tag / release manual | `odoo-dev gate` con digest del candidato y archivo de evidencia firmada + aprobación humana en entorno protegido (`environment: production`). | Evidencia ausente, de otro commit/digest, omitida o sin plan de restauración DB + filestore. |

## Plantilla base para GitHub Actions

Guardar como `.github/workflows/odoo-ci.yml` en el repositorio de tus módulos
(fijar siempre las acciones de terceros por SHA completo antes de activar en producción):

```yaml
name: Odoo Addons CI/CD

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  static-and-security:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install odoo-dev CLI
        run: pip install odoo-dev-toolkit
      - name: Validate addons, security and change impact
        run: |
          for dir in addons/*/; do
            if [ -f "${dir}__manifest__.py" ]; then
              odoo-dev validate-addon "$dir" -v 19 --json
            fi
          done
          odoo-dev security ./addons -v 19 --strict --json
          odoo-dev preflight ./addons -v 19 --base origin/main --json

  odoo-tests:
    needs: static-and-security
    runs-on: ubuntu-24.04
    services:
      postgres:
        image: postgres:17-alpine
        env:
          POSTGRES_USER: odoo
          POSTGRES_PASSWORD: odoo_ci_ephemeral_password
          POSTGRES_DB: postgres
        options: >-
          --health-cmd "pg_isready -U odoo"
          --health-interval 5s --health-timeout 3s --health-retries 20
        ports:
          - 5432:5432
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Install and run Odoo tests in isolated container
        run: |
          docker run --rm --network host \
            -v "${PWD}/addons:/mnt/extra-addons:ro" \
            odoo:19.0 \
            odoo --db_host=127.0.0.1 --db_port=5432 \
              --db_user=odoo --db_password=odoo_ci_ephemeral_password \
              -d ci_test -i mi_modulo --stop-after-init \
              --test-enable --test-tags /mi_modulo

  docker-audit:
    needs: odoo-tests
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - name: Audit rendered production Compose and image digest
        env:
          ODOO_IMAGE: ${{ vars.CANDIDATE_IMAGE_DIGEST }}
          TARGET_PLATFORM: linux/amd64
        run: |
          docker compose -f compose.yaml -f compose.prod.yaml config --format json | \
            bash /ruta/confiable/audit-release.sh \
              --odoo-service odoo --image "$ODOO_IMAGE" --platform "$TARGET_PLATFORM"
```

## Equivalencia rápida en GitLab CI

| Job GitHub Actions | Etapa `.gitlab-ci.yml` | Notas clave |
| :--- | :--- | :--- |
| `static-and-security` | `stage: lint_security` | `allow_failure: false`, imagen Python 3.12 con `odoo-dev` fijado. |
| `odoo-tests` | `stage: test_odoo` | `services: [postgres:17-alpine]`, validar conteo de tests > 0 y segundo paso con `-u`. |
| `docker-audit` | `stage: security_audit` | `needs: [odoo-tests]`, runner sin socket Docker montado, `audit-release.sh` + Trivy remoto. |
| `release` (`gate`) | `stage: deploy` | `when: manual`, `environment: production` protegido, credenciales solo en este job. |

## Validación dinámica de seguridad en staging (enfoque Strix)

Las reglas estáticas (`odoo-dev security --strict`, `odoo-dev audit-compose`)
bloquean errores evidentes en segundos, pero no reemplazan pruebas dinámicas
contra el staging aislado:

1. Despliega el digest candidato en un **staging aislado** (sin correo, pagos ni webhooks reales).
2. Verifica con evidencia reproducible (PoC) que un usuario sin grupo no puede leer ni exportar modelos restringidos, que la compañía A no accede a registros de la compañía B y que las rutas públicas (`auth="public"`/`none`) rechazan entradas malformadas.
3. Si tu equipo usa escáneres dinámicos autónomos (como [Strix](https://github.com/usestrix/strix)) o suites de seguridad sobre el staging aislado, ejecútalos siempre contra una copia desechable con presupuesto acotado y registra cada hallazgo confirmado como prueba de regresión antes de aprobar `odoo-dev gate`.

## Fuentes

- [GitHub Actions, sintaxis y seguridad de workflows](https://docs.github.com/en/actions/reference/security/secure-use)
- [GitLab CI/CD, configuración de pipelines](https://docs.gitlab.com/ci/yaml/)
- [Docker Compose, representación efectiva](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Odoo 19, ejecución de pruebas](https://www.odoo.com/documentation/19.0/developer/reference/addons/testing.html)
