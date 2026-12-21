# Qué se comprobó en el asistente de desarrollo

El 16 de diciembre de 2026 se crearon tres proyectos temporales en macOS arm64, con Python 3.12.12, entornos independientes y PostgreSQL 17.10. Cada base vacía tuvo un rol propio sin privilegios de superusuario, creación de roles o creación de bases. PostgreSQL escuchó únicamente en un socket Unix privado. No se usaron datos de clientes.

| Fuente local identificada | HTTP local | Prueba de acceso y compañías de practica_demo | Comprobación adicional |
| --- | --- | --- | --- |
| Odoo 17.0 | 17069 | 1 caso aprobado | Se reprodujo el fallo al faltar pkg_resources y se resolvió con setuptools 81.0.0. |
| Odoo 18.0 | 18069 | 1 caso aprobado | Instalación de report_xlsx 18.0.1.1.3 del repositorio local de OCA confirmada en ir_module_module. |
| Odoo 19.0+e-20260518 | 19069 | 1 caso aprobado | Se confirmó web_enterprise instalado desde la propia distribución, sin añadir una ruta Enterprise externa. |

Para reproducirlo en una máquina de desarrollo, sigue el [manual](../skills/devops/odoo_workspace/references/primer-proyecto.md), usa `practica` como proyecto, añade reporting-engine solo en 18 y crea el módulo `practica_demo` con la serie de cada proyecto. Ejecuta `workspace refresh` y `./odoo-local init` en cada base nueva. Los requisitos de Python se instalaron con uv en entornos temporales. Se ejecutó el Python de cada proyecto desde la raíz de su fuente con `-B -s -m odoo -c RUTA_LOCAL_CONF -i practica_demo --test-tags /practica_demo --stop-after-init --no-http`. En 18 la lista de instalación fue `practica_demo,report_xlsx`. Comprueba el resumen de Odoo y los estados de los módulos en esa base.

Se arrancaron los tres lanzadores simultáneamente. Tras esperar al arranque, cada petición GET a `/web/login` devolvió 200 y el campo login. Una primera consulta prematura agotó su espera. Después se apagaron los procesos y el clúster temporal.

**Límites.** El acceso HTTP comprobó el formulario, sin iniciar sesión con credenciales. Las pruebas del addon generado sí comprobaron acceso y separación de compañías en el ORM. En 17 y 19 aparecieron mensajes de formato de texto reStructuredText durante la carga de mail. El resumen de Odoo registró cero fallos y cero errores de prueba. Se verificó la instalación de report_xlsx, sin certificar un libro contable. No se probó PDF, rendimiento con datos masivos, migración de una base real, autenticación por contraseña en TCP, actualización de un cliente ni despliegue. Los resultados corresponden a las copias disponibles. Repetir en las revisiones exactas de cada entrega.
