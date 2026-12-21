# Seguridad operativa de Linux, Docker y Odoo

Aplicar esta revisión sobre el sistema existente. Confirmar qué permite el
proveedor, cómo se despliega y quién administra el sistema. Registrar evidencia
de configuración efectiva, no solo del archivo en el repositorio.
Antes de desplegar, aplicar la [auditoría de CI/CD](../../../core/odoo_linting_cicd/references/security-gates.md).
No autorizar la promoción si falta evidencia.

| Capa | Regla | Cómo comprobarla |
| --- | --- | --- |
| Linux | Distribución con soporte y parches. Identidades personales con sudo limitado. SSH por clave desde red administrativa, VPN o acceso gestionado. | Revisar usuarios y accesos. Validar cambios de SSH con `sshd -t` y abrir una segunda sesión de prueba antes de cerrar la que funciona. |
| Red | Exponer el proxy TLS. Mantener PostgreSQL, ClickHouse, el puerto interno de Odoo y el socket de Docker fuera de la red pública salvo una necesidad explícita y controlada. | Contrastar reglas del proveedor, firewall, redes Docker y puertos publicados. Comprobar el acceso desde la red que corresponde. |
| Docker daemon | Restringir el grupo `docker`, el socket y el acceso remoto al daemon. El acceso al daemon rootful equivale en la práctica a privilegios administrativos del host. | Enumerar quién controla el daemon y qué servicios montan el socket. Un montaje `:ro` del socket no convierte a la API de Docker en solo lectura. |
| Contenedores | Ejecutar Odoo con el usuario no root soportado por su imagen. Conservar perfiles de aislamiento. Evitar `privileged`, el namespace del host y capacidades innecesarias. | Revisar el usuario, capacidades, perfil de seguridad y mounts efectivos. Confirmar que filestore, temporales y generación PDF siguen funcionando. |
| Imágenes y secretos | Fijar el digest que se probó, actualizarlo mediante CI y obtener secretos del entorno elegido. | Identificar el digest desplegado y el origen de cada credencial. Revisar que secretos no estén en Git, capas, logs ni estén disponibles para servicios que no los necesitan. |
| Odoo | Usar `dbfilter` ajustado al dominio previsto y `list_db = False` cuando quede una base por destino. Proteger `admin_passwd` y bloquear el acceso público al gestor de bases. Activar `proxy_mode` detrás de un proxy confiable. | Comprobar login y selección de DB por dominio. Desde el acceso público, verificar que el gestor no está disponible y que nadie puede saltarse el proxy usando el puerto de Odoo. |
| PostgreSQL y analítica | Rol propio de Odoo sin superusuario. Actores de backup, replicación y lectura analítica separados cuando tienen privilegios distintos. | Revisar conexiones, acceso por host y permisos. Verificar que los destinos de staging no apuntan a producción y que el reporte respeta la autorización. |
| Datos y recuperación | Respaldo coordinado de DB y filestore, cifrado y con acceso y retención definidos. Rotación de logs y vigilancia de disco y WAL. | Restaurar en otro entorno. Verificar login, adjuntos, operación de negocio y, cuando aplique, atraso y conciliación con ClickHouse. |

## Controles que requieren revisar el entorno

- En un host Docker dedicado al perfil estricto, dejar el proxy fuera del
  proyecto Compose de la aplicación. Mantener las bases en redes privadas.
  Evitar acceso al socket también mediante `use_api_socket`, variables del
  daemon y volúmenes externos sin revisar. Verificar los procesos efectivos,
  límites de memoria, CPU y PIDs, y la rotación de logs en el host.
- En la imagen de Odoo ensayar `user: odoo`, `cap_drop: [ALL]`,
  `no-new-privileges:true` y raíz de solo lectura, con escrituras limitadas al
  filestore, sesiones y temporales. Probar PDF, render de assets e instalación
  además del login. Ajustar los permisos del volumen en el aprovisionamiento.
  Mantener separados el rol administrador de PostgreSQL y el de Odoo.

- Docker modifica reglas de filtrado para puertos publicados. Una regla UFW por
  sí sola no demuestra que un puerto publicado esté cerrado. Evitar publicar el
  puerto cuando solo se consume dentro de la red privada. Si hace falta
  publicarlo, comprobar la dirección de escucha, IPv4/IPv6 y las reglas
  efectivas desde el origen permitido y uno no permitido. Conservar las reglas
  de red gestionadas por Docker salvo un diseño probado para reemplazarlas.
- Mantener el seccomp predeterminado y AppArmor o SELinux cuando estén
  disponibles. Evaluar `no-new-privileges`, capacidades mínimas y raíz de solo
  lectura en staging. Odoo necesita escribir en su directorio de datos y puede
  necesitar archivos temporales. Comprobar también el arranque de PostgreSQL
  y sus permisos antes de imponer `user:` o eliminar capacidades.
- Rootless y `userns-remap` son opciones de aislamiento. Validar previamente
  ownership de volúmenes, límites de recursos, proxy y mecanismos de backup.
  Para Compose o cualquier gestor existente, administrar el daemon por un canal
  restringido y mantener ese acceso fuera del contenedor de la aplicación.
- Compose puede montar secretos como archivos. Usar `*_FILE` solo cuando el
  entrypoint lo soporte en la imagen exacta, o adaptar el mecanismo de
  configuración. Limitar también quién puede leer el archivo en el host y en
  sistemas de CI. Evitar pedir o compartir un `docker inspect` completo
  cuando contiene variables de entorno. Preferir campos seleccionados como
  usuario, puertos, límites y mounts.

Estos controles complementan las pruebas de acceso dentro de Odoo.
Consultar la [skill de ACL y reglas](../../../business/odoo_security_introduction/SKILL.md)
para validar usuario, compañía y permisos funcionales. Los cambios de red,
identidad o Docker se ensayan en un entorno representativo con acceso de
recuperación disponible.

- [Docker Engine, modelo de seguridad](https://docs.docker.com/engine/security/)
- [Docker, acceso al daemon](https://docs.docker.com/engine/security/protect-access/)
- [Docker, firewall y puertos publicados](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker, perfil seccomp](https://docs.docker.com/engine/security/seccomp/)
- [Docker, modo rootless](https://docs.docker.com/engine/security/rootless/)
- [Docker Compose, secretos](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Ubuntu Server, OpenSSH](https://ubuntu.com/server/docs/how-to/security/openssh-server/)
- [Odoo, configuración de despliegue](https://www.odoo.com/documentation/18.0/administration/on_premise/deploy.html)
