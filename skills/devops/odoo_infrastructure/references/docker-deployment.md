# Odoo en Docker, de desarrollo a producción

## Desarrollo y pruebas con Docker Compose

El [Compose de desarrollo](../assets/compose.dev.yaml) usa Odoo 19 y PostgreSQL
17, con red Compose, volúmenes independientes y web solo en loopback. Requiere
Docker Compose con `configs.content` (2.23.1 o posterior). Copiar el archivo
a un directorio privado nuevo, fuera de Git y del contexto de build. Ejecutar
allí una sola vez la creación de secretos. La carpeta 0700 limita el acceso
local y cada archivo montado debe resultar legible por el UID del contenedor.
La aplicación recibe únicamente su propio secreto. En esta receta se usan
archivos porque Compose puede rechazar secretos procedentes del entorno en
servicios con raíz de solo lectura.

<!-- odoo-example: {"versions":[19],"level":"source-reviewed","requires":"Desarrollo local Odoo 19; ejecutar desde una copia del Compose, con directorio addons y puerto loopback."} -->
```shell
set -eu
mkdir -p addons
mkdir -m 700 .secrets
openssl rand -hex 24 > .secrets/pg_admin
openssl rand -hex 24 > .secrets/odoo_db
chmod 0444 .secrets/pg_admin .secrets/odoo_db
docker compose -p odoo-dev -f compose.dev.yaml up -d --wait db
docker compose -p odoo-dev -f compose.dev.yaml run --rm odoo odoo \
  -d odoo_dev -i base --without-demo=all --stop-after-init --no-http
docker compose -p odoo-dev -f compose.dev.yaml up -d odoo
```

Abrir `http://127.0.0.1:8069/web/login`. La primera instalación en una base
local puede crear credenciales predeterminadas. Cambiarlas antes de compartir
el entorno. Si 8069 está ocupado, definir `ODOO_DEV_PORT` en la sesión.

Para ejecutar pruebas de un addon, crear o colocar `example_items` en
`addons/`. Usar otro nombre de proyecto Compose para que la prueba tenga
base y volúmenes propios. El servicio de prueba se ejecuta una sola vez con
`run` y sin publicar el puerto.

<!-- odoo-example: {"versions":[19],"level":"source-reviewed","requires":"Usar proyecto Compose de pruebas separado y un addon Odoo 19 instalado desde el directorio addons."} -->
```shell
odoo-dev validate-addon addons/example_items --odoo-version 19
docker compose -p odoo-test -f compose.dev.yaml run --rm odoo odoo \
  -d odoo_test -i example_items --without-demo=all --stop-after-init \
  --test-tags /example_items
docker compose -p odoo-test -f compose.dev.yaml down
```

Revisar el log y comprobar que se ejecutaron los tests esperados. El comando
`down` conserva los volúmenes. Para repetir una instalación limpia, usar un
proyecto de prueba nuevo o gestionar los volúmenes desechables explícitamente.
Para adaptar la receta a otra serie, verificar etiqueta disponible, entrypoint,
versiones PostgreSQL y dependencias del addon. El Compose local está probado en
la combinación indicada. El script SQL inicial crea `odoo_dev` y `odoo_test`
con dueño `odoo`, sin superusuario, creación de roles ni creación de bases.
PostgreSQL solo ejecuta ese script al inicializar el volumen. Para un volumen
existente conservar las credenciales y revisar permisos antes de migrar.
Regenerar los archivos no cambia las contraseñas en PostgreSQL. Para probar
esta receta sin tocar datos anteriores usar un nombre de proyecto nuevo.
Las etiquetas de desarrollo permiten cambios. Auditar por digest antes de
considerar cualquier imagen para un entorno compartido.

## Elegir cómo se opera el despliegue

Primero identificar cómo despliega el equipo hoy: quién construye la imagen,
quién la promueve, dónde viven los datos y quién ejecuta la recuperación.
Conservar ese flujo si cubre las necesidades. El criterio para cambiar de
plataforma es una brecha operativa concreta, como la falta de trazabilidad,
recuperación probada o alta disponibilidad requerida.

| Situación | Recorrido recomendado |
| --- | --- |
| Docker en un servidor Linux y sin plataforma establecida | Usar Compose directo. Versionar la definición, promover el digest aprobado y operar con el proxy y el mecanismo de secretos del equipo. |
| Un pipeline o plataforma ya gestiona Odoo | Integrar pruebas, upgrade y verificación en ese pipeline. Mantener sus redes, secretos y almacenamiento si ya satisfacen los requisitos. |
| El equipo quiere administrar Compose y el proxy desde una consola | Evaluar Coolify si facilita esa operación. Comparar la configuración efectiva con la del repositorio y acordar cómo se restaura la base. |
| El equipo necesita una estructura nueva para construir imágenes Odoo con varios repositorios | Evaluar Doodba como base de construcción, con la plataforma de despliegue elegida por el equipo. |

## Flujo de entrega portable

1. **Pull request.** Ejecutar el validador estático e instalar el addon en una
   base desechable. Usar una instancia de revisión cuando ayude a comprobar UX.
2. **Auditoría obligatoria.** Aplicar el [control de seguridad de CI/CD](../../../core/odoo_linting_cicd/references/security-gates.md)
   al digest y la configuración efectiva del destino. Detenerse ante un
   bloqueo o evidencia incompleta y repetir antes de pasar a producción.
3. **Staging.** Desplegar el digest candidato, preparar base y filestore
   coherentes y ensayar el upgrade. Aislar correo, cron, pagos, webhooks y CDC
   de producción antes de arrancar una copia.
4. **Producción.** Promover el digest ensayado y aprobado. Verificar respaldo y ventana de
   cambio. Ejecutar la actualización una vez, con los procesos que puedan
   acceder al esquema detenidos según el plan de migración.
5. **Verificación.** Comprobar login, operación de negocio, cola, reporte y
   atraso de ClickHouse cuando aplique. Conservar un criterio de recuperación
   del código y otro de restauración de DB y filestore.

En Compose directo, CI publica el artefacto y el operador o pipeline lo
promueve desde un proyecto Compose identificado por entorno. Mantener en Git
la definición y el digest que corresponde a cada entorno. Los secretos viven en
el mecanismo ya usado por el equipo. Coolify, si se adopta, ejecuta la parte de
publicación y proxy. Los checks de Odoo y la recuperación de datos siguen en
el flujo de entrega del proyecto.

- [Odoo.sh, ramas y entornos como referencia del flujo](https://www.odoo.com/documentation/master/administration/odoo_sh/getting_started/branches.html)
- [Docker, usar Compose en producción](https://docs.docker.com/compose/how-tos/production/)
- [Coolify, integración opcional con Docker Compose](https://coolify.io/docs/services/configuration/docker-compose)
- [Tecnativa, plantilla Doodba](https://github.com/Tecnativa/doodba-copier-template)

## Staging y producción

- **Artefacto.** Construir o fijar una imagen por digest con Odoo, addons OCA y
  propios y dependencias reproducibles. Probar el mismo artefacto que irá al
  siguiente entorno. Registrar cambios en DB y versión de addons.
- **Servicios y acceso.** Publicar Odoo mediante proxy TLS, con PostgreSQL
  privado. Configurar `proxy_mode` detrás del proxy controlado, filtro de DB,
  permisos mínimos y el canal de websocket o longpolling de la serie. Guardar
  credenciales con el mecanismo de secretos del entorno. Separar el rol de
  arranque/administración de la DB del rol normal de Odoo. Usar los permisos
  que requiere la instalación y actualización del esquema, sin superusuario
  como rol de aplicación.
- **Persistencia.** Conservar PostgreSQL y el filestore de Odoo, incluidos los
  adjuntos externos si existen. Coordinar respaldo y restauración del par.
  Probar la restauración en otra base y confirmar lectura de adjuntos.
- **Recursos.** Aplicar presupuestos explícitos a Odoo, PostgreSQL y
  consumidores analíticos. Medir conexiones, memoria, p95 y WAL. Ver
  [dimensionamiento](postgresql-odoo-sizing.md) y [verificación](postgresql-verification.md).
- **Promoción.** En CI probar instalación y código. En staging restaurar
  datos anonimizados, ejecutar upgrade una vez sin workers de otra versión
  conectados, y verificar login, operaciones clave, cron/cola y reportes.
  Antes de promover, establecer ventana, criterio de abortar y restauración
  de DB y filestore. Volver a una imagen anterior puede ser insuficiente si
  el esquema ya cambió.
- **Diagnóstico.** Empezar con `docker compose ps`, logs de Odoo y PostgreSQL,
  eventos de memoria y el estado de salud. `pg_isready` demuestra que
  PostgreSQL acepta conexiones, y el acceso de Odoo requiere una prueba con
  el rol, DB y red reales. Un 502, un error ORM y un OOM requieren evidencia
  distinta. Ver [debugging Odoo](../../odoo_debugging/SKILL.md) para aislar la causa.

- [Odoo 19, imagen y entrypoint](https://github.com/odoo/docker/blob/master/19.0/entrypoint.sh)
- [Odoo, despliegue](https://www.odoo.com/documentation/18.0/administration/on_premise/deploy.html)
- [Docker, orden de inicio y healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker, secretos en Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker, contenido de configuración](https://docs.docker.com/reference/compose-file/configs/)
- [PostgreSQL, inicialización de la imagen oficial](https://hub.docker.com/_/postgres)
- [psql, variables y comillas](https://www.postgresql.org/docs/17/app-psql.html)
- [Odoo 19, selección de pruebas](https://www.odoo.com/documentation/19.0/developer/reference/addons/testing.html)
