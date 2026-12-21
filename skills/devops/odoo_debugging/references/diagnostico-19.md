# Diagnósticos para Odoo 19

Busca el identificador de `case_checks`. Cada entrada propone un experimento
con datos ficticios en una copia aislada. La serie indica dónde se observó o
se planteó el riesgo. Confirma el código instalado antes de atribuir la causa.
Las rutas de fuente parten del paquete Python `odoo` de la versión 19.0.

## Valores que cambian al guardar o borrar

**Cálculo obsoleto al borrar · unlink-compute.** Crea dos pares idénticos de
registros con relación opcional. En uno vacía el enlace con `write`. En el
otro borra el destino con `unlink` y verifica que el vínculo quede vacío si
corresponde `ondelete='set null'`. Compara el cálculo en pantalla y, si usa
`store=True`, el valor persistido tras finalizar cada operación, desde una
transacción nueva. Si divergen, revisa `@api.depends`, el sentido de la
relación y posibles escrituras SQL. En `orm/models.py`, `unlink` llama a
`modified(self._fields, before=True)` y después invalida la caché. Comprueba
qué dependencias se programaron antes de proponer una sobrescritura.

**Ajuste que se reactiva · boolean-setting.** Prueba primero la clave ausente
con el valor predeterminado. Guarda verdadero y después falso, reabriendo
ajustes cada vez. En `addons/base/models/ir_config_parameter.py`, pasar
`False` o `None` a `set_param` elimina una clave existente. Con un valor
predeterminado verdadero puede reaparecer activada. Revisa la conversión de
`addons/base/models/res_config.py` y todo lector personalizado. En Python
`bool('False')` da verdadero. Verifica que la interfaz y el consumidor
coincidan también con el valor explícito falso.

**Adjunto fuera de rango · attachment-size.** Revisa `file_size` en
`addons/base/models/ir_attachment.py` y `Integer` en `orm/fields_numeric.py`.
Si la columna efectiva es `int4`, prueba el contrato con metadatos de
2 147 483 647 y 2 147 483 648 bytes. Simula la carga. Comprueba que el límite
se valida antes de escribir y que el rechazo evita adjuntos huérfanos.
Conserva el tamaño real y distingue este fallo de un límite del proxy.

## Permisos y aislamiento

**Lectura de empleado · employee-access.** En `addons/hr/models/hr_employee.py`
se delegan campos en `hr.version` mediante `version_id`. Aísla el primer
campo que falla. Compara la petición web y la consola con el mismo usuario,
modo de superusuario, compañías y grupos. Revisa permisos de modelo, reglas
de registro y restricciones del campo. Prueba acceso legítimo y denegación
a un dato restringido. Evita elevar privilegios para ocultar la excepción.

**Ruta sin usuario · anonymous-route.** Con `auth='none'` puede faltar la
base o el usuario. Consulta `_auth_method_none` y `_auth_method_public` en
`addons/base/models/ir_http.py`. Reproduce con sesión, sin sesión y, si
procede, sin base. Verifica qué código lee `request.env.user` antes de
autenticar y que los recursos protegidos sigan inaccesibles.

**Almacenamiento externo · staging-storage.** Antes de iniciar la copia,
bloquea la salida a servicios reales. Sustituye el proveedor por un doble que
registre las operaciones sin datos sensibles. Revisa identidades heredadas
del entorno, configuración y permisos efectivos. Ensaya alta, lectura y baja
con objetos ficticios. La neutralización de la base por sí sola no demuestra
que el proceso esté aislado.

## Rendimiento y consistencia

**Carga del cliente · session-load.** En `addons/web/models/ir_http.py`
sigue la llamada de `webclient_rendering_context` a `session_info`. Mide con
y sin agregaciones personalizadas, con el mismo rol y volúmenes crecientes.
Compara tiempo hasta poder interactuar, consultas y bytes. Evalúa solicitar
los indicadores al abrir el panel. Si hay caché, prueba su invalidación y
el cambio de compañía o usuario. Es un riesgo que requiere medición.

**Documento secundario · optional-pdf.** Provoca un fallo controlado al
renderizar. Si el documento es obligatorio, exige atomicidad. Si es opcional,
prueba que la acción principal persista y que se pueda reintentar el documento
una sola vez sin duplicados. Si se usa un punto de restauración
(`savepoint`), captura el error esperado fuera del bloque. Evita confirmar la
transacción manualmente. Un efecto externo ya emitido requiere control aparte.

## Interfaz y pruebas

- **Estilos · asset-units.** Reduce el fallo a una regla con `min()` o `max()`
  y las mismas unidades. Comprueba el compilador instalado y el resultado
  del paquete de recursos normal y en depuración. Valida dos anchos de pantalla.
- **Selección del menú · menu-query.** Para enlaces que comparten ruta, prueba
  la ruta sola, cada filtro y el mismo filtro con los parámetros reordenados.
  Comprueba el elemento activo al recargar y volver atrás.
- **Comentario XML · xml-comment.** Aísla el archivo indicado por el primer
  error. El texto de un comentario XML no admite `--`. Valida la sintaxis
  primero y después prueba la instalación y actualización del módulo.
- **Campo aparentemente ausente · field-language.** Conserva usuario, vista
  y registro. Cambia solo el idioma y localiza el nombre técnico en la vista
  resuelta. Revisa traducciones, visibilidad y grupos antes de crear un campo.
- **Datos demo · demo-fixtures.** Verifica la base, el puerto y la ubicación de
  la redirección. En `tools/config.py`, `--with-demo` es opcional en 19.0.
  Declara datos de prueba o crea una base desechable con la opción adecuada.
  Un 303 hacia inicio de sesión también puede responder a la política de acceso.

### Hipótesis pendiente de verificación

Con una redirección manual en el navegador, observar `opaqueredirect` y
estado cero deja sin confirmar el destino final. Verifica en un navegador
real contra un servidor de prueba, con un destino válido y otro caducado.
Mantén las URL firmadas fuera de la evidencia. Esta hipótesis queda fuera
de las recomendaciones automáticas.
