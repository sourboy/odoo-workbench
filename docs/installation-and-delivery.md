# Desde la instalación hasta la entrega

## Primera ejecución y elección de flujo

`make install` desde el repositorio abre el asistente al terminar de instalar
las dependencias. Si utilizas pip o uv directamente, ejecuta `odoo-dev setup`.
El gestor de paquetes por sí solo no abre diálogos. También aparece antes de
la selección de editor de `odoo-skills-mcp setup` en una terminal interactiva.

El asistente muestra las series registradas y las que faltan. Pulsa Enter
para conservar las actuales, escribe `ayuda` para obtener instrucciones por
rama o introduce una carpeta para revisarla y confirmar el registro.
Después describe el trabajo, elige la recomendación u otra opción y guarda,
si quieres, el orden de pasos en un archivo de preferencias.

```bash
odoo-dev setup
odoo-dev workflow "Reporte con millones de movimientos contables"
odoo-dev workflow "Reporte de ventas" --choose bigdata \
  --steps inspect,sources,measure,design,implement,render,risk,impact,test,security,gate \
  --save equipo.json
odoo-dev plan "Reporte de ventas" -v 19 --config equipo.json
```

Los seis flujos cubren módulos, correcciones, reportes, alto volumen,
migración y entrega. El orden elegido guía el trabajo. Pasa el mismo
`--config equipo.json` al plan, al laboratorio y al control de entrega.
Los requisitos de seguridad se calculan independientemente de la lista de pasos.
El archivo se crea sin sobrescribir. No contiene rutas ni credenciales.

En una terminal interactiva, `odoo-dev test ADDON -v 19 --run` y
`odoo-dev impact ADDONS -v 19 --run` presentan fuentes, comprobaciones previas,
riesgos y selección antes de iniciar Docker. Enter en la confirmación final cancela.
En el laboratorio el plan sirve para revisión. Se ejecutan las pruebas de
instalación y actualización del candidato, no todas las tareas del plan.
En CI, con `--json` o sin terminal, se evita la interacción. Un asistente
de IA puede consultar primero `odoo-dev setup --json` y presentar al usuario
la decisión antes de ejecutar código.

## Fuentes y migraciones

```bash
# Acepta la carpeta de una serie o una carpeta con varios checkouts.
odoo-dev sources /ruta/Odoo --register
odoo-dev sources -v 19
odoo-dev verify -v 19 --addon account --model account.move --method action_post --field amount_total
odoo-dev verify -v 19 --from-version 17 --model res.partner --method name_get
odoo-dev verify ./addons-19 -v 19 --before ./addons-17 --from-version 17 --json
```

El registro común es `~/.config/odoo-dev/sources.json`. El entorno
`ODOO_DEV_SOURCES` puede apuntar a otro archivo JSON de pares serie y ruta
absoluta. Para una consulta se admite `--source RUTA` y `--from-source RUTA`.
Una ruta registrada diferente requiere revisión explícita del archivo.
No hay descargas automáticas. Si falta la serie, seguir la
[guía de fuentes de Odoo](https://www.odoo.com/documentation/19.0/administration/on_premise/source.html).
La validación lee la serie de `odoo/release.py` y exige archivos de ORM y base.
No demuestra que la copia sea completa, oficial o idéntica al código desplegado.
Fijar la revisión de Community y de cada addon Enterprise, OCA o privado.

En consultas directas, añadir `--addon` por proveedor y repetir `--field`
o `--method`. Sin proveedor se usa base. Para auditar código señalar el
árbol de addons propios con las dependencias adicionales. El verificador
sigue imports relativos literales desde los inicializadores, modelos,
herencias, métodos, campos, algunos alias, callbacks y vistas XML.
Indica los archivos y líneas de definición relativos a la fuente o al proyecto.
La firma es descriptiva. No valida todas las combinaciones de argumentos,
el MRO final, métodos generados, dominios, imports condicionales, QWeb ni
extensiones de Studio. Los nombres similares son pistas. Confirmar el contrato
y probar con el registro real. Una verificación con cero referencias necesita
revisión explícita en el control de entrega.

Para migraciones usar las dos revisiones del proyecto. `--from-version`
contrasta las consultas y contratos de ambos árboles. Sin `--before` se
consulta el mismo código en ambas series y pueden aparecer diferencias
del manifiesto. Además, probar la migración desde una copia restaurada
con datos históricos. El laboratorio de una sola serie no realiza ese proceso.

## Riesgo y volumen

```bash
odoo-dev risk ./addons-19 -v 19 --before ./addons-17 --from-version 17 --record-count 20000000 --strict
```

Sin base anterior se examinan las fuentes actuales. Con `--before` se revisan
archivos modificados completos y contratos retirados, incluidas líneas que
pueden ser anteriores al cambio. El nivel máximo es conservador. Un hallazgo
requiere comprobación, no demuestra corrupción. Se detectan patrones de
cálculo, búsquedas, archivos, adjuntos, SQL y permisos. El detector puede
omitir operaciones dinámicas y producir alertas sobre código seguro. No lee
filestore ni base de datos. `--strict` devuelve estado 1 ante riesgo alto o
crítico. La [guía de trabajo](../skills/core/odoo_task_generation/references/development-workflows.md)
detalla las pruebas de carga, integridad y recuperación.

## Comprobación obligatoria de entrega

Integrar el comando en un trabajo protegido que condicione cualquier promoción.
Usar el ejecutable de una distribución confiable fuera del checkout candidato.
El equipo debe verificar la procedencia del artefacto, calcular su digest y
controlar el entorno. El comando comprueba la evidencia asociada a ese digest,
sin descargar el artefacto ni lanzar despliegues. En una primera ejecución sin
evidencia devuelve estado 1, `request` y `fingerprint` para preparar el trabajo.
No guardar los resultados dentro del árbol analizado.

```bash
odoo-dev gate ./addons -v 19 --config equipo.json --before ./anterior \
  --artifact "$ARTIFACT_DIGEST" --json

# Etapa obligatoria después de reunir evidencia. Usar un directorio nuevo por ejecución.
odoo-dev gate ./addons -v 19 --config equipo.json --before ./anterior \
  --artifact "$ARTIFACT_DIGEST" --evidence "$EVIDENCE_FILE" \
  --receipt-dir "$RECEIPT_DIR" --json
```

En migración añadir `--from-version` a ambas órdenes. Usar el mismo volumen,
configuración, artefacto `sha256:` seguido de 64 dígitos hexadecimales,
fuentes y candidato. El identificador vincula estos datos, la base anterior,
los módulos y los controles exigidos. Sin `--before` se prueban todos los
addons del alcance. La carpeta debe ser estable y contener solo los addons.
Se excluyen rutas ocultas, cachés, archivos compilados y directorios ignorados
por el inventario. No se admiten enlaces en las fuentes de entrega.

### Evidencia de interfaz

Si el análisis detecta cambios de vistas, menús, acciones de ventana o archivos
de interfaz en `static/src`, `preflight` muestra `ui_files` y el control `ux`.
El pipeline protegido debe incluirlo en los resultados firmados de `gate`.
Registra la serie, rol, compañía, acción, vista y datos de prueba. Conserva
evidencia de creación, guardado, reapertura, filtros, estado vacío, errores y
pantalla estrecha según el flujo. Para grandes volúmenes añade tiempos y memoria.

El detector es estático. Las vistas dinámicas y otros cambios indirectos
requieren revisión del equipo. La firma valida que CI informó el resultado.
El comando por sí mismo no abre un navegador ni evalúa la calidad visual.

### Formato de evidencia

El verificador exige el sobre JSON `{"payload": ..., "hmac_sha256": "..."}`.
El responsable de CI obtiene los resultados auténticos y genera el sobre
en un trabajo aislado. El siguiente fragmento muestra la serialización tras
validar el origen y el resultado de los trabajos, sin generar resultados de prueba.

```python
import hmac
import json
import os
import time
from odoo_dev.gate import canonical

def seal(fingerprint, verified_checks, verified_tests):
    payload = {
        "fingerprint": fingerprint,
        "issued_at": int(time.time()),
        "checks": verified_checks,
        "tests": verified_tests,
    }
    key = os.environ["ODOO_DEV_GATE_KEY"].encode()
    signature = hmac.new(key, canonical(payload), "sha256").hexdigest()
    return json.dumps({"payload": payload, "hmac_sha256": signature})
```

- Proveer `ODOO_DEV_GATE_KEY` desde un secreto aleatorio de al menos 32 bytes
  exclusivo del firmante y verificador protegidos. No entregarlo al asistente,
  a Odoo, a código del PR ni al runner que ejecuta módulos. No firmar JSON
  presentado por el propio candidato. Usar [aislamiento de CI](https://docs.github.com/en/actions/reference/security/secure-use).
- Cada entrada de `checks` usa la clave de `request.checks`, un `status`
  igual a `passed` y una `reference` al resultado verificable del trabajo.
  El verificador confía en el firmante para la autenticidad de esas referencias.
  Siempre exige seguridad, staging, permisos, revisión y una restauración ensayada.
  Sin árbol anterior exige `change_scope` para documentar la comprobación independiente
  del alcance y de posibles eliminaciones. Las referencias afectadas exigen
  `regression`. La revisión previa con `odoo-dev preflight` muestra estos requisitos
  y jamás emite aprobaciones. Puede exigir migración,
  restauración, integridad, adjuntos, conciliación, carga, revisión de avisos
  y aprobación del riesgo. `load` requiere también `rows` entero positivo,
  `peak_mib`, `budget_mib`, `p95_ms` y `budget_ms` positivos. Cada valor
  observado debe estar dentro del presupuesto definido por el equipo.
- `tests[addon][etapa]` contiene los resultados de `install` y `upgrade` del
  [laboratorio](odoo-dev.md#laboratorio-optativo) o resultados equivalentes
  verificados. Cada etapa exige `ok` verdadero, `observed_series` coincidente,
  `tests` entero positivo, `exit_code` cero, `errors_in_log` falso y
  `failed_tests` vacío. Los casos deben ejercitar el comportamiento afectado.
- Se rechazan evidencias futuras, de más de 24 horas, modificadas o de otro
  candidato. La vigencia de 24 horas es la política inicial de esta herramienta.
  `checks_passed` es una condición del pipeline. Mantener los demás controles
  del [proceso de entrega](../skills/core/odoo_linting_cicd/references/security-gates.md).

## Asistente en Aplicaciones de Odoo

1. En un entorno de pruebas, exportar la variante de la serie real con
   `odoo-dev guard /ruta/extra-addons -v 19`. Las series disponibles para
   esta integración son 17, 18 y 19. Se crea `odoo_dev_guard` sin sobrescribir.
   El complemento no necesita la CLI, el SDK de Docker ni MCP en el servidor.
2. Configurar el modo de operación antes de instalar el asistente. Por defecto
   la activación desde las vistas protegidas se bloqueará sin aprobación.
   Solo en un laboratorio aislado se puede usar `ODOO_DEV_LAB=1` sin
   directorio de aprobaciones. No configurar esa variable en producción.
3. En el servidor de entrega montar el directorio emitido por el CI protegido
   en **solo lectura** y definir `ODOO_DEV_APPROVALS` como ruta absoluta
   dentro del servidor. Nunca montarlo desde una carpeta modificable por Odoo
   o por quien solicita el cambio. El servidor confía en la procedencia del
   montaje, comprueba nombre, serie, vencimiento y hash del módulo y no recibe
   el secreto de CI. Publicar el directorio solo tras finalizar el job con éxito.
4. Incluir el directorio padre en `addons_path`, reiniciar el proceso según
   el despliegue, actualizar la lista de aplicaciones e instalar el complemento
   técnico `odoo_dev_guard` con un administrador. Quitar el filtro de aplicaciones
   si hace falta. La instalación inicial del propio asistente debe supervisarse
   desde el mecanismo de despliegue, dado que aún no está cargado.
5. En Aplicaciones, al pulsar Activar en tarjeta, lista o formulario, revisar
   fuentes, flujo, pasos y estado. Las rutas del equipo se usan para preparar
   una orden de verificación que el administrador puede copiar. No se abren
   desde el servidor ni registran automáticamente el equipo de un visitante.
   No introducir credenciales. La selección es temporal y no cambia la evidencia.
   Cancelar deja el módulo sin instalar. Al confirmar se vuelve a verificar el
   estado antes de llamar al método nativo.

Se mantienen los nodos originales para otras vistas heredadas. No se reemplaza
el método de instalación ni se interceptan RPC, tareas automáticas, instalación
por dependencias, módulos de datos importados, `odoo-bin -i` ni actualizaciones.
La interfaz por sí sola no protege esas rutas. Restringirlas mediante permisos
y la política de entrega del equipo. Para retirar el asistente, desinstalarlo
en la base antes de eliminar su carpeta del servidor.
