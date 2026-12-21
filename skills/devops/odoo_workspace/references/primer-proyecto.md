# Tu primer proyecto de Odoo, de la carpeta a la pantalla de acceso

Imagina que mantienes una tienda en Odoo 18 y mañana debes trabajar en una clínica en 19. Quieres poder abrir ambos proyectos a la vez, saber dónde programar y probar un cambio sin tocar la otra base. Esta guía funciona en **Windows (PowerShell), macOS y Linux**. Los nombres son de ejemplo.

**Si tu equipo ya tiene un proyecto en Docker**, empieza por su README, su archivo de Compose y sus volúmenes. Conserva ese entorno. Puedes revisar los módulos directamente con `odoo-dev preflight ./addons -v 18`. Crear otro entorno es opcional.

## 0. Elige tu modalidad (Docker o código fuente local)

| Modalidad | Ideal para | Requisitos en tu equipo | Comando inicial |
| :--- | :--- | :--- | :--- |
| **Opción A · Docker Compose (`--docker`)** | **Empezar rápido en Windows, macOS o Linux** sin compilar C ni instalar PostgreSQL local. | Docker Desktop o Docker Engine (Compose v2.23+). | `odoo-dev workspace init . -v 18 --docker --preview` |
| **Opción B · Fuentes locales** | Depurar el código core de Odoo línea a línea o trabajar sin Docker. | Python 3.12, compiladores C, PostgreSQL local y checkout de Odoo. | `odoo-dev workspace init . -v 18 --community-only --preview` |

### Arranque rápido con Docker (Opción A · Windows, macOS y Linux)

1. Crea o entra en una carpeta vacía donde quieras el proyecto (por ejemplo `mkdir tienda && cd tienda`), previsualiza y crea el entorno endurecido (no requiere clonar Odoo):
   - **Windows (PowerShell), macOS o Linux (en la carpeta actual con `.` o `--here`):**
     - `odoo-dev workspace init . -v 18 --docker --preview`
     - `odoo-dev workspace init . -v 18 --docker`
   - *(Opcional)* Si prefieres centralizar todo en `~/OdooProjects/<nombre>-<serie>` (o `--home RUTA`), pasa el nombre del proyecto en lugar de `.`:
     - `odoo-dev workspace init tienda -v 18 --docker --preview`
     - `odoo-dev workspace init tienda -v 18 --docker`
   - Si el nombre de la carpeta actual no es un identificador válido (ej. empieza por número), puedes indicar uno explícito con `--name mi_tienda`.
2. Si usaste la opción con nombre, entra en la carpeta creada (`~/OdooProjects/tienda-18.0` en macOS/Linux o `%USERPROFILE%\OdooProjects\tienda-18.0` en Windows). Si usaste `.`, ya estás dentro.
3. Inicializa la base y arranca el contenedor endurecido (`user: odoo`, `cap_drop: [ALL]`, `read_only: true`, loopback `127.0.0.1` y secretos aleatorios en `.secrets/` fuera de Git):
   - **macOS / Linux:** `./odoo-local init` y luego `./odoo-local`
   - **Windows (PowerShell):** `./odoo-local.ps1 init` y luego `./odoo-local.ps1`
4. Abre `http://127.0.0.1:18069/web/login` y cambia la contraseña inicial.
5. Crea tu primer módulo en `addons/custom/`, valídalo y ejecuta sus tests en un contenedor desechable:
   - `odoo-dev scaffold addons/custom/mi_modulo -v 18`
   - `odoo-dev validate-addon addons/custom/mi_modulo -v 18`
   - `odoo-dev workspace refresh .`
   - `./odoo-local test mi_modulo` (o `./odoo-local.ps1 test mi_modulo` en Windows)

Si quieres aprender el flujo con código fuente local y PostgreSQL instalado en tu equipo, continúa con las secciones 1 a 5 (válidas también para Windows con PowerShell: usa `py -3.12 -m venv .venv`, `.venv\Scripts\python.exe`, `%APPDATA%\postgresql\pgpass.conf` y `./odoo-local.ps1`).

## 1. Qué necesitas para fuentes locales (Opción B) y cómo saber si lo tienes

Abre la terminal. Ejecuta cada comando por separado. Si uno falla, resuelve ese paso antes de seguir.

| Comando | Qué debes ver |
| --- | --- |
| `odoo-dev doctor --json` | El catálogo carga y el resultado incluye `"ok":true`. |
| `odoo-dev sources` | Aparece la serie del cliente entre las fuentes disponibles. |
| `python3.12 --version` | El ejemplo se probó con Python 3.12. Comprueba la compatibilidad de tu revisión. |
| `psql --version` y `pg_isready -h 127.0.0.1 -p 5432` | El cliente está instalado y un servidor local acepta conexiones. |
| `git --version` | Git está disponible si vas a clonar repositorios. |

Si falta PostgreSQL, sigue la [instalación oficial para tu sistema](https://www.postgresql.org/download/). Instala también las bibliotecas de compilación que pide [Odoo para tu plataforma](https://www.odoo.com/documentation/19.0/es/administration/on_premise/source.html). Un error al compilar psycopg2 suele requerir comprobar que `pg_config` esté disponible. Para LDAP revisa los encabezados de LDAP y SASL. Si la base ya está en un contenedor, usa su puerto publicado **solo en localhost**. Evita iniciar un segundo servidor en el mismo puerto.

Las fuentes son el servidor y sus módulos nativos. Si ya tienes las carpetas, usa `odoo-dev sources ~/Odoo --register` ajustando la ruta. El programa lee `odoo/release.py`. La carpeta puede llamarse de cualquier manera. Si necesitas bajar solo Community 18, ejecuta `git clone --branch 18.0 --single-branch https://github.com/odoo/odoo.git ~/Odoo/odoo-18.0` y registra esa raíz. Para proyectos del mismo año con revisiones distintas, conserva dos copias fijadas por commit y selecciona la correcta con `--source`. Evita cambiar de rama en una copia que otro proyecto usa.

## 2. Crea la tienda sin mezclar clientes

El camino guiado es `odoo-dev workspace`. Elige la serie del cliente, escribe `tienda`, acepta la carpeta sugerida y deja vacías las rutas de Enterprise y OCA si trabajas con Community sin extensiones. Revisa el resumen antes de confirmar. Para hacerlo manualmente, estos comandos son equivalentes cuando tu fuente de 18 es Community.

1. Mira el plan con `odoo-dev workspace init tienda -v 18 --community-only --preview`. Todavía no se ha creado nada.
2. Crea con `odoo-dev workspace init tienda -v 18 --community-only`.
3. Entra con `cd ~/OdooProjects/tienda-18.0` y abre `README.md` en tu editor. Sus comandos llevan tus rutas y puertos concretos.
4. Ejecuta `odoo-dev workspace check .`. Es normal que avise de que falta crear el entorno Python.

| Dónde mirar | Qué guardar |
| --- | --- |
| `AMBIENTE.md` | Mapa local generado automáticamente que explica cómo está repartido tu ambiente completo o mono-ambiente, puertos, BD y `addons_path` activo (ignorado por Git, se actualiza en `workspace refresh .`). |
| `AGENTS.md` | Mapa de contexto portátil para cualquier IA (serie, qué carpetas editar y cuáles son solo lectura). |
| `.odoo-dev-project.json` | Fija la serie del proyecto para no repetir `-v` en `plan`, `style`, `security` o `preflight`. |
| `docs/context.md`, `architecture.md`, `requirements.md` | Documentación funcional y técnica del cliente para humanos e IA (sin secretos ni rutas personales). |
| `addons/custom/mi_modulo/` | Tu código exclusivo de este cliente. Aquí debe estar el manifiesto de cada módulo propio. |
| `addons/shared/` | Módulos propios transversales reutilizados en varios proyectos (solo lectura dentro del cliente). |
| `addons/oca/reporting-engine/` | Un repositorio OCA completo por carpeta. |
| `addons/third-party/proveedor/` | Repositorios de otros autores, con licencia y revisión conocidas. |
| `addons/enterprise/` | Solo si eliges una copia local autorizada. Déjala vacía si Enterprise ya está en la fuente o usas una ruta externa. |
| `.venv/` | Python y paquetes exclusivos del proyecto (en modo fuentes locales). |
| `config/local.conf` | Configuración generada. Incluye una clave maestra aleatoria. Mantenla privada. |
| `data/filestore/tienda_18_dev/` | Adjuntos de esta base después del arranque. Nunca los intercambies con otra base. |
| `backups/` | Espacio local privado. Crear la carpeta no hace copias de seguridad. |
| `config/production.conf.example` | Plantilla comentada para preparar el destino con tu equipo. |

### Organización multi-proyecto (Hub de Arquitecto vs. Proyecto directo)

Ambas opciones conviven sin estorbarse:

- **Opción directa (1 o pocos proyectos):** entra en cualquier carpeta vacía y ejecuta `odoo-dev workspace init . -v 18 --docker` (o usa `--no-hub` / `--home RUTA`).
- **Opción Hub de Arquitecto (muchos clientes y versiones):** centraliza motores, Enterprise, módulos propios reutilizables, caché OCA y memoria técnica en una sola raíz:
  1. Previsualiza y crea el Hub: `odoo-dev workspace hub init ~/Odoo --preview` y luego `odoo-dev workspace hub init ~/Odoo`.
  2. Coloca fuentes en `~/Odoo/core/`, copias autorizadas en `~/Odoo/enterprise/<serie>/`, tus addons transversales en `~/Odoo/catalog/shared-addons/<serie>/`, repos OCA en `~/Odoo/catalog/oca/<serie>/<repo>/` y fichas verificadas en `~/Odoo/knowledge/cases/`.
  3. Crea cada cliente aislado dentro de `~/Odoo/projects/` reutilizando tu catálogo en solo lectura:
     `odoo-dev workspace init cliente_norte -v 19 --docker --with-shared --use-oca reporting-engine --preview`
  4. Consulta todo tu ecosistema con `odoo-dev workspace hub status`.

El código de Odoo se comparte por ruta. Cada proyecto conserva su propia base, rol, dependencias Python y directorio de datos. Guarda en Git el código propio, los tests y un registro de las revisiones necesarias para reconstruirlo. Los archivos locales generados, credenciales, fuentes privadas, bases y adjuntos quedan fuera del repositorio. Puedes revisar esto con `git status --ignored` desde tu repositorio.

## 3. Prepara Python

Desde la carpeta de la tienda crea el entorno:
- **macOS / Linux:** `python3.12 -m venv .venv` y `.venv/bin/python -m pip check`
- **Windows (PowerShell):** `py -3.12 -m venv .venv` y `./.venv/Scripts/python.exe -m pip check`

Ejecuta la línea de instalación de requisitos que viene en tu `README.md`. Usa el Python de esa carpeta incluso si tienes otro entorno activo. En el editor selecciona el intérprete `.venv` **de este proyecto**.

Con la fuente 17 probada, instalar solo los requisitos produjo un error al importar `pkg_resources`. La línea generada para 17 añade `'setuptools<82'` dentro del entorno. Se comprobó con 81.0.0. Esta compatibilidad es temporal por la [retirada de pkg_resources](https://setuptools.pypa.io/en/latest/history.html). Vuelve a comprobarla si actualizas el código fuente. No apliques esa restricción a todos tus proyectos.

## 4. Crea una base local vacía

Primero confirma que ese puerto apunta a tu servidor de desarrollo. En otra terminal, `psql -h 127.0.0.1 -p 5432 -d postgres -c 'SELECT current_user, current_database(), inet_server_port()'` identifica la sesión. Si tu administrador tiene otro nombre, añade `-U nombre_del_administrador` a los comandos administrativos. Si no dispones de permisos, tu DBA puede crear el rol y la base.

1. Crea el rol con `createuser -h 127.0.0.1 -p 5432 --no-superuser --no-createdb --no-createrole -P tienda_18_dev`. Escribe una contraseña nueva cuando la pida. El administrador crea la base para que Odoo pueda trabajar con un rol limitado.
2. Ejecuta `createdb -h 127.0.0.1 -p 5432 -O tienda_18_dev tienda_18_dev`. Si la base o el rol ya existen, comprueba de quién son. No borres nada para resolver el conflicto.
3. Si PostgreSQL requiere contraseña, edita en privado `~/.pgpass` sin borrar otras entradas. Añade una línea con el formato `127.0.0.1:5432:tienda_18_dev:tienda_18_dev:CONTRASEÑA_LOCAL`. Sustituye el último campo en el editor. Aplica `chmod 600 ~/.pgpass`. Para sockets y caracteres especiales consulta [PostgreSQL](https://www.postgresql.org/docs/17/libpq-pgpass.html). Nunca pegues la contraseña en un chat.
4. Comprueba con `psql -h 127.0.0.1 -p 5432 -U tienda_18_dev -d tienda_18_dev -c 'SELECT current_database(), current_user'`. Ambos resultados deben ser `tienda_18_dev`.

En un clúster compartido, verifica también las reglas de conexión y los permisos de otras bases. El filtro de Odoo solo limita la selección de base en la aplicación. El aislamiento completo requiere permisos en PostgreSQL o instancias separadas.

## 5. Arranca y verifica

Ejecuta `./odoo-local init` una vez sobre la base vacía. Este paso carga los módulos básicos y termina por sí solo. Luego inicia con `./odoo-local`. Espera el mensaje de carga del registro y abre [la tienda](http://127.0.0.1:18069/web/login) si conservaste ese puerto. Deberías ver el formulario de acceso. Usa las credenciales iniciales de tu instalación local y cámbialas en el primer acceso. Son distintas del rol PostgreSQL y de la clave maestra. Pulsa Ctrl+C para parar.

El lanzador comprueba el proyecto y usa `python -m odoo` desde la fuente elegida, incluso en distribuciones sin odoo-bin. Arranca en 127.0.0.1 con los cron desactivados. Usa un entorno de proceso limpio. Si tu integración depende de variables especiales, revísalas con el equipo antes de preparar un arranque específico. Desactivar cron no bloquea el correo, los pagos ni las llamadas HTTP iniciadas a mano. Para probar restauraciones usa datos anonimizados, sin credenciales reales y con las salidas externas bloqueadas.

## 6. Añade código propio, OCA y Enterprise

**Tu primer módulo.** Con el servidor parado, ejecuta `odoo-dev scaffold addons/custom/tienda_items -v 18`. Sustituye el autor del manifiesto y revisa las dependencias. Ejecuta `odoo-dev workspace refresh .` y `odoo-dev preflight .`. El primer comando incorpora las carpetas que contienen módulos. El segundo revisa lo que escribiste. Reinicia, activa el modo desarrollador y actualiza la lista en Aplicaciones. Quita el filtro de aplicaciones si el módulo técnico no aparece. Revisa el código antes de activarlo en tu base local. El ejemplo requiere asignar su grupo de usuario para ver el menú.

**Una librería de reportes.** Busca primero el [manifiesto de report_xlsx de la OCA para 18.0](https://github.com/OCA/reporting-engine/blob/18.0/report_xlsx/__manifest__.py). Si encaja, ejecuta `git clone --branch 18.0 --single-branch https://github.com/OCA/reporting-engine.git addons/oca/reporting-engine`. Revisa licencia, dependencias y cambios. Registra el commit con `git -C addons/oca/reporting-engine rev-parse HEAD`. Luego usa `odoo-dev workspace refresh .`. Odoo recibe la ruta del repositorio que contiene report_xlsx. El módulo solo se instala al activarlo o si lo requiere otra dependencia. Si tu módulo usa esa funcionalidad, incluye `report_xlsx` en su lista `depends`.

**Enterprise.** Con acceso autorizado, identifica el directorio que contiene directamente `web_enterprise`. Puedes crear otra tienda con `odoo-dev workspace init tienda_plus -v 18 --enterprise ~/Odoo/enterprise-18.0 --oca ~/Odoo/OCA/18.0/reporting-engine --preview`. Sustituye las rutas y quita `--preview` solo al estar conforme. Enterprise separado se coloca antes de las rutas Community en la configuración. Si la distribución ya incluye web_enterprise, no agregues otra copia. Si quieres Community, utiliza una fuente limpia y `--community-only`. Un manifiesto que diga 1.0 no prueba la serie. Verifica la rama y el commit del proveedor.

## 7. Pasa de una versión a otra

Crea la clínica con `odoo-dev workspace init clinica -v 19` si tienes derecho a usar la edición detectada. Vuelve a seguir su propio README. Ejecuta `odoo-dev workspace list` para ver dónde vive cada cliente. El primer proyecto 18 propone 18069 y el primer 19 propone 19069. Otro proyecto 18 bajo la misma carpeta recibe el siguiente puerto disponible en ese inventario. La herramienta no reserva puertos del sistema ni consulta otros servidores PostgreSQL. Si un servicio externo ya usa ese puerto, elige otro con `--port 18170` al crear el proyecto.

Personaliza la carpeta común con `--home ~/Clientes` y utiliza esa misma opción al listar. Puedes elegir un puerto PostgreSQL local con `--pg-port 5544`, un socket con `--pg-host /ruta/al/socket` y una o más rutas externas con `--oca`. Mantén nombres de proyecto únicos si varios directorios comparten el mismo clúster.

**Migrar la tienda a 19** implica crear otro entorno, adaptar el código y ensayar la migración de una copia de la base junto con su filestore. Cambiar una rama o el número del manifiesto no migra los datos. Con ambas revisiones completas, ejecuta `odoo-dev preflight ~/OdooProjects/tienda-19.0 --before ~/OdooProjects/tienda-18.0 --from-version 18`. Compara saldos, adjuntos, permisos y reportes antes de considerar la entrega.

## 8. Pide a la IA una revisión que puedas comprobar

Prueba con esta petición en tu editor.

> Revisa mi cambio contra el commit anterior a la tarea. Antes de editar, identifica la serie, las dependencias y el comportamiento actual. Si propones usar un método, muéstrame dónde está definido. Dime qué módulo o reporte podría romperse, qué pruebas corriste y qué falta verificar. No despliegues ni cambies una base real.

En una copia con Git, usa `odoo-dev preflight . --base HEAD` para cambios sin confirmar. Si ya hiciste commit, compara con el commit real de inicio, por ejemplo `--base HEAD~1` para un único commit. Sin Git usa `--before /ruta/a/la/copia/anterior`. Sin una base de comparación se examina el estado actual y podrían pasar inadvertidas eliminaciones. Dentro de un workspace se revisa `addons/custom`. Para otros consumidores, revisa también la raíz común de sus módulos.

Una referencia sin resolver exige revisar la fuente y el registro cargado. Una coincidencia de nombre tampoco demuestra que los argumentos o permisos sean correctos. Para un cómputo contable con millones de apuntes, exige medir memoria, tiempo y bloqueos, probar lotes reanudables y conciliar resultados. Una revisión local nunca aprueba el despliegue. El equipo debe ejecutar pruebas de instalación y actualización en una copia, restaurar base y filestore, auditar el artefacto y validar la evidencia con `odoo-dev gate` en CI protegido.

## Si algo falla

| Síntoma | Primer paso |
| --- | --- |
| El navegador no responde | Espera a que acabe el arranque, mira el puerto de `workspace list` y lee el primer error de la terminal. |
| No veo el módulo | Comprueba que está directamente bajo la carpeta esperada, ejecuta `workspace refresh`, reinicia y actualiza la lista. |
| Aparecen dos módulos iguales | Comprueba las rutas y la versión. Elige un solo proveedor sin borrar archivos de otro cliente. |
| No autentica PostgreSQL | Repite la prueba de psql con el host, puerto, rol y base del README. Comprueba permisos de .pgpass. |
| Una factura perdió su PDF | Verifica primero base, directorio de datos, filestore y permisos. Conserva las copias. Nunca vacíes el filestore como primer intento. |
| Falta algo que sí funciona en el servidor | Compara los commits de Odoo, Enterprise, OCA y módulos propios, paquetes Python, módulos instalados y permisos. |

La estructura y los nombres de este asistente son decisiones de Odoo Dev. Las referencias para contrastarlas son la [configuración oficial del desarrollador](https://www.odoo.com/documentation/18.0/es/developer/tutorials/setup_guide.html), la [instalación desde fuentes](https://www.odoo.com/documentation/19.0/administration/on_premise/source.html), la [plantilla de repositorios de la OCA](https://github.com/OCA/oca-addons-repo-template/blob/master/copier.yml), los [roles de PostgreSQL](https://www.postgresql.org/docs/17/app-createuser.html) y la [guía de despliegue de Odoo](https://www.odoo.com/documentation/19.0/es/administration/on_premise/deploy.html).
