# Auditoría obligatoria antes de desplegar Odoo

Emitir **BLOQUEADO** si falta una comprobación aplicable, se omitió, falló,
caducó o pertenece a otro candidato. Registrar el paso pendiente, su responsable
y cómo repetirlo. Una lista del MCP sirve para planificar la revisión. Solo
el pipeline protegido puede autorizar la promoción. Conservar la plataforma
actual del equipo y exigir estos resultados también al despliegue manual.

## Qué se permite y qué bloquea cada etapa

| Etapa | Usar y conservar como evidencia | Bloquear |
| --- | --- | --- |
| PR y cambios de CI | Runner aislado y efímero, permisos de lectura, revisión independiente de workflows y políticas. Pre-commit de la rama OCA, pylint-odoo, Bandit o Semgrep, Trivy o Gitleaks para secretos y análisis de dependencias. | Secretos reales, credenciales de entrega, runner de producción o código de un PR no confiable ejecutado con permisos de escritura. Acciones sin SHA verificado. |
| Pruebas Odoo | Instalar en DB vacía y probar actualización con datos de prueba previos. Contar pruebas ejecutadas. Probar lector, escritor, usuario sin acceso y dos compañías, también por RPC, exportación y reporte. | Cero pruebas, instalación fallida, acceso cruzado o validación solo como administrador. Un menú oculto no demuestra autorización. |
| Construcción | Fijar base, addons y dependencias. Usar secretos efímeros de BuildKit. Analizar Dockerfile, configuración efectiva, dependencias e imagen final por plataforma. Registrar materiales (SBOM), origen del build y digest. | Paquetes descargados sin versión o integridad, secretos en ARG, ENV, logs o capas. Promover por etiqueta mutable, reconstruir después de aprobar o desplegar desde el repositorio de candidatos sin auditoría. |
| Antes de staging | Auditar todos los servicios y el host destino. Revisar Linux, proxy TLS, selección de DB, permisos de volúmenes y roles de datos. Identidad de lectura del registro. | Cualquier secreto detectado, hallazgo HIGH o CRITICAL, SO fuera de soporte, base de avisos vencida, inventario vacío, digest distinto o aislamiento insuficiente. Incluye hallazgos sin parche. |
| Staging aislado | Restaurar DB y filestore coherentes y anonimizados. Desconectar pagos, correo, webhooks, cron y CDC reales antes de arrancar. Ensayar upgrade, adjuntos, login, websocket según serie, PDF, trabajos y reporte con carga. | Staging con destinos productivos, fuga por SQL o ClickHouse, duplicados, errores de memoria o desviaciones de totales, latencia y lag sobre el presupuesto acordado. |
| Producción | Repetir la auditoría del artefacto exacto y la configuración del destino. Exigir resultados anteriores, aprobación protegida, respaldo y recuperación ensayada. Promover por digest, una actualización por DB y exclusión mutua durante migración. | Aprobación fuera del flujo protegido, auto-deploy por push, credenciales antes de aprobar, cambio de artefacto o configuración después del control, ausencia de restauración viable. |
| Operación | Revisar usuario efectivo, límites y puertos, login, adjuntos, negocio, p95, OOM, WAL, colas y conciliación. Volver a escanear ante avisos nuevos. | Continuar la promoción con alarmas críticas o revertir solo el contenedor tras un cambio incompatible del esquema. Recuperar datos y código de forma coordinada. |

Para ACL y dominios consultar la [guía por serie](../../../business/odoo_security_introduction/SKILL.md).
Para SQL y ClickHouse comprobar permisos antes de agregar datos. Separar roles
de aplicación, migración, backup, CDC y consulta. Ejercitar la denegación con
dos compañías incluso cuando la respuesta viene de una caché o tabla agregada.

## Comprobación ejecutable en Docker Compose

El [script de auditoría](../assets/audit-release.sh) consume la salida JSON de
Compose en memoria por stdin. Exige Bash, jq, Trivy, la CLI de esta biblioteca
y acceso de lectura al registro. Ejecutar desde un runner confiable con
herramientas y política fijadas fuera del control del candidato. Preparar
`ODOO_IMAGE` desde el build autenticado con el valor completo
`registro/repositorio@sha256:…`, `TARGET_PLATFORM` según el host y `AUDIT_SCRIPT`
con la ruta absoluta del script revisado. Usar exactamente los mismos archivos,
perfiles, entorno e interpolación que en la entrega. Desactivar trazas de shell.

<!-- odoo-example: {"versions":[15,16,17,18,19,20],"level":"source-reviewed","requires":"Control externo al ORM. Bash, jq, Compose, odoo-dev y Trivy 0.77.0. Proyecto Linux detrás de proxy externo. Usar la imagen de la serie destino."} -->
```shell
set -euo pipefail
docker compose -f compose.yaml -f compose.prod.yaml config --format json |
  bash "${AUDIT_SCRIPT:?}" --odoo-service odoo \
    --image "${ODOO_IMAGE:?}" --platform "${TARGET_PLATFORM:?}"
```

- `odoo-dev audit-compose` por sí solo comprueba configuración estática.
  El perfil supone un proxy externo al proyecto, Linux y addons en imagen.
  Solo admite puertos 8069/8072 de Odoo por loopback o sin publicar. Exige
  digest de cada servicio y el candidato esperado. Rechaza bind mounts,
  capacidades adicionales, modo host, socket Docker, modo privilegiado y
  variables de credenciales conocidas. Requiere `no-new-privileges` y para
  Odoo además usuario explícito no root, `cap_drop: [ALL]` y `read_only: true`.
  Proveer volumen de datos y temporales escribibles. Medir y fijar recursos.
- El script comprueba vigencia de la base de Trivy y analiza imágenes remotas
  por digest y plataforma sin necesitar el socket. Devuelve error al primer
  bloqueo. Para varias arquitecturas ejecutar un trabajo por destino. No
  compartir el JSON completo de Compose ni el reporte crudo de secretos.
- Si el equipo usa proxy integrado, K8s, Odoo.sh, Coolify u otro mecanismo,
  aplicar una política equivalente sobre su configuración efectiva. Adaptar
  la política mediante revisión separada cuando el entorno necesite otros
  puertos o montajes. El Compose local de desarrollo debe fallar este perfil.
- Verificar en [Linux y Docker](../../../devops/odoo_infrastructure/references/deployment-security.md)
  UID efectivo, firewall, volúmenes externos, seccomp, procedencia de imágenes,
  inyección de secretos, permisos en PostgreSQL y restauración. Estos aspectos
  requieren evidencia adicional. El script no ejecuta Odoo ni inspecciona el host.

## Cerrar todas las vías de promoción

En GitHub Actions declarar dependencias obligatorias con `needs` para tests,
auditoría y staging. Si se agrega un job final con `always()`, debe rechazar
todo resultado distinto de `success`. Reservar las credenciales de entrega para
el job final con entorno protegido. En GitLab usar etapas y dependencias
obligatorias con `allow_failure: false` y entorno protegido. En cualquier
plataforma desactivar los disparadores que salten el control, incluidos
webhooks directos y gestores que reconstruyan la imagen.

Conservar commit, serie, plataforma, digest por servicio, versión de política,
configuración sin secretos, fecha y versión de escáner y base, hallazgos,
pruebas y aprobación. Un cambio exige repetir los controles afectados. Si se
sospecha un falso positivo, documentar el paquete y la aplicabilidad, obtener
revisión independiente y volver a evaluar. La implementación incluida no
acepta exclusiones globales ni omite hallazgos sin arreglo. Registrar los
medios y bajos con responsable y fecha, priorizando el impacto funcional.
No sustituir la auditoría de autorización por el umbral de un escáner.

## Fuentes

- [GitHub Actions, permisos y código no confiable](https://docs.github.com/en/actions/reference/security/secure-use)
- [GitHub Actions, dependencias de jobs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitLab, configuración de pipelines](https://docs.gitlab.com/ci/yaml/)
- [Docker, secretos durante el build](https://docs.docker.com/build/building/secrets/)
- [Docker, representación efectiva de Compose](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker, aislamiento y capacidades](https://docs.docker.com/engine/security/)
- [Trivy, códigos de salida y fin de soporte](https://trivy.dev/docs/latest/configuration/others/)
- [Trivy, informe e inventario de componentes](https://trivy.dev/docs/latest/configuration/reporting/)
- [Odoo 19, pruebas del servidor](https://www.odoo.com/documentation/19.0/developer/reference/addons/testing.html)
