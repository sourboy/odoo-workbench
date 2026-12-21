---
name: odoo-linting-cicd
description: CI/CD de Odoo, auditoría de seguridad antes de desplegar, controles Docker, instalación, permisos, pruebas y upgrades.
---

# CI/CD y auditoría de seguridad

Ejecuta `odoo-dev security RUTA -v 19 --strict --json` en el candidato. Separa fallos de análisis,
privilegios globales y avisos de revisión humana. El control de entrega exige corregir errores,
revisar avisos y renovar la evidencia firmada cuando cambie la política. No reutilices informes de
otro artefacto.

Ejecutar `odoo-dev gate` sobre el candidato desde CI protegido. Revisar [controles por flujo y riesgo](../odoo_task_generation/references/development-workflows.md) y rechazar evidencias incompletas o ajenas al artefacto.


**Bloquear el despliegue** hasta comprobar en el pipeline el artefacto exacto
y la configuración de destino. Consultar la [matriz por etapa y el control
ejecutable](references/security-gates.md) y la [plantilla práctica de pipeline CI/CD](references/cicd-pipeline.md)
antes de promover a staging o producción.
Un escaneo ausente, fallido, omitido o vencido mantiene el bloqueo.

1. En PR separar revisión de código, secretos, dependencias y permisos del runner.
   Usar [impacto entre módulos](../../business/odoo_module_interaction/references/change-impact.md)
   para elegir las pruebas del cambio y sus consumidores contra el commit base.
2. Probar Odoo real con los perfiles de usuario y compañías que usarán el módulo.
3. En Docker analizar el digest final, secretos, plataforma y configuración
   efectiva. Bloquear HIGH y CRITICAL. Verificar también el [host](../../devops/odoo_infrastructure/references/deployment-security.md).
4. Para producción exigir pruebas en staging, restauración ensayada y aprobación
   protegida. Registrar los controles ejecutados, hallazgos y pendientes.

## Validar la rama y el addon

Copiar configuración mantenida de la misma rama del repositorio/OCA y fijar
versiones compatibles. No asumir que black/isort/flake8/pylint usan los mismos
hooks o versiones en todas las series. Consultar --list-msgs en pylint instalado;
los códigos W79xx de la receta anterior no constituían un catálogo fiable.

CI necesita Odoo real, dependencias Python/sistema de la serie, addons_path y
PostgreSQL accesible con credenciales de prueba. -i instala en DB nueva; -u solo
actualiza addon instalado. Ejecutar --test-enable --test-tags /addon --stop-after-init,
comprobar tests ejecutados (cero tests no es éxito) y logs de error de instalación.
No ejecutar tests Odoo con pytest desnudo como sustituto del loader.

Separar lint, instalación, tests funcionales/permisos y upgrade. Para performance,
dataset reproducible y presupuesto justificado, no tiempo absoluto universal en CI.
No desactivar timeout de requests porque Nginx tenga timeout: no controla la llamada
saliente de Python. Usar timeout y retries según contrato idempotente.

La CI de esta biblioteca audita su propio código y paquete. Cada repositorio de
Odoo debe conectar sus controles a su mecanismo de entrega.
