---
name: odoo
description: Enrutar desarrollo y diagnóstico Odoo por versión, extensiones nativas, seguridad, reportes y cargas de big data.
---
# Desarrollo Odoo con evidencia

En una revisión transversal usa `odoo-dev analyze RUTA -v 19 --before ANTERIOR --json`. Sustituye
la serie por la confirmada. Empieza por el primer bloqueo de `actions`, abre solo la skill indicada
y exige un caso que pueda refutar la propuesta. Cada control queda pendiente hasta contar con
evidencia.

1. Confirmar serie del servidor, edición, commits y dependencias instaladas. El
   manifiesto custom es una pista, no prueba de la versión del servidor.
2. Usar find_skill_for_task con tarea y odoo_version. Para un fallo empezar por
   devops/odoo_debugging; para nuevo desarrollo core/odoo_native_extension.
3. Consultar get_skill_status y leer la skill con odoo_version. Extraer código con
   get_code_examples solo para esa serie. Un ejemplo revisado contra fuentes no
   equivale a un addon instalado o probado.
4. Consultar find_existing_addons y buscar alternativas fuera del índice local
   antes de un módulo nuevo. Reutilizar configuración, campos, modelos dedicados,
   vistas heredadas y hooks.
   No editar core, copiar métodos completos ni sustituir workflows con SQL. Un
   override mínimo con super puede ser necesario; justificarlo y probarlo.
5. Validar permisos, multiempresa, instalación/upgrade y resultado funcional en
   la serie destino. Para big data medir filas tocadas, consultas, memoria,
   concurrencia y frescura. No seleccionar SQL solo por el tamaño de una tabla.
6. Incorporar casos anonimizados con core/odoo_knowledge_maintenance, incluyendo
   reproducción, versión, fuentes, pruebas y límites. No promover automáticamente.

## Rutas por tarea

- [Impacto de cambios y regresión entre módulos](../../business/odoo_module_interaction/references/change-impact.md).

- Modelos: models/odoo_fields, models/odoo_orm_api, models/odoo_constraints.
- Interfaz nativa: views/odoo_views_basic y views/odoo_actions_buttons.
- Seguridad: business/odoo_security_introduction y models/odoo_multi_company.
- Analítica: business/odoo_bigdata_patterns y business/odoo_analytics_pipeline.
- Fallos y rendimiento: devops/odoo_debugging y devops/odoo_profiling.
- CI/CD y despliegue: core/odoo_linting_cicd y devops/odoo_infrastructure.
  Bloquear la entrega sin auditoría de seguridad aprobada para el candidato y su entorno.

Los documentos sin versión explícita pueden mostrar variantes incompatibles.
Los fragmentos sin revisión vigente no deben tratarse como recetas ejecutables.
