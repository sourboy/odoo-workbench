# Mantener y alimentar Odoo Dev

## Qué cambió y por qué

El servidor anterior infería versiones ausentes como 15, buscaba palabras en lugar
de comprobar compatibilidad y elegía SQL por tamaño de tabla ignorando la operación.
Las guías incluían `numbercall` eliminado en 17 (es en 18), OWL 3 en 19 (la rama
consultada contiene 2.8.4), SQL con falsa autorización y lotes con OFFSET/commit.
Se corrigieron esas rutas y las referencias relacionadas. El wheel ahora incluye
skills en la ubicación del paquete, no bajo un directorio src ajeno al import.

Esto no constituye auditoría exhaustiva de todas las recetas históricas. La matriz
curada cubre XML, cron y transiciones ORM/controller/hooks/OWL documentadas; todas
requieren comprobar dependencias instaladas y prueba Odoo antes de entregar un addon.

## Separar los casos privados de la biblioteca pública

Guarda las fichas, capturas, trazas y configuraciones reales fuera del repositorio.
Antes de publicar una lección, escribe una reproducción mínima con datos inventados.
Conserva síntoma, versión, condición del fallo, resultado esperado y prueba. Sustituye
identificadores de clientes, rutas, nombres de módulos internos, servidores y cifras
operativas. Omite credenciales, URL privadas y revisiones de repositorios internos.
Una captura de pantalla necesita revisión visual, incluidos nombres y notificaciones.

Ejecuta `make privacy` antes de compartir cambios y revisa el diff que vas a enviar.
El control automatizado cubre patrones conocidos. Una revisión humana debe comprobar
si los ejemplos podrían identificar una instalación o un cliente.

## Incorporar un caso puntual

Para notas internas, sigue la [bitácora privada](manual-de-uso.md#documentar-y-consultar-casos).
Solo después de una revisión humana se propone una referencia al catálogo.

1. Pedir `get_case_template(title, odoo_version)`; devuelve borrador JSON.
2. Reproducir en entorno de prueba; registrar commit, dependencias, permisos,
   dataset anonimizado, comandos y resultados. Nunca inventar métricas.
3. Redactar una reproducción ficticia independiente en `skills/<dominio>/<skill>/references/case-<tema>.md` y enlazar desde
   SKILL.md. Indicar draft/validated/deprecated y versiones realmente probadas.
4. Extraer una regla general solo si la evidencia la sostiene; modificar la fuente
   existente para no crear recetas contradictorias.
5. Añadir regresión si cambia comportamiento MCP; ejecutar `make test` y `make validate`.
6. Revisar diff y publicar por el proceso Git habitual. El MCP no se autoentrena,
   no recoge conversaciones y no modifica conocimiento sin revisión.

## Conocimiento privado y prioridad

`ODOO_SKILLS_DIR` tiene prioridad, seguido por `ODOO_SKILLS_EXTRA_DIRS` (separador
del sistema, `:` en Unix), luego checkout/paquete. Rutas iguales se resuelven a la
primera raíz; una skill sobrescrita reemplaza la carpeta completa, no mezcla sus
referencias. Usar rutas nuevas para casos privados que no deben ocultar el catálogo.
No guardar datos/credenciales del cliente en el repositorio público.

Una skill nueva requiere name y description claros en frontmatter. La búsqueda
por metadatos permite descubrirla sin modificar el intent map; añadir sinónimos
curados solo cuando una prueba demuestra un fallo de selección.

## Verificación y entrega

`make test`: decisiones, manifest, búsquedas, aislamiento de referencias y sesión
MCP stdio real. `make validate`: metadatos mínimos, enlaces Markdown locales y
rutas del mapa de intenciones. No comprueba destinos HTTP ni ejecuta snippets Odoo.
Para un addon: instalación/upgrade en serie exacta, lógica funcional, ACL/reglas,
multiempresa y, si procede, latencia/memoria y reintentos con datos representativos.

Reconstruir wheel y comprobar instalación fuera del checkout antes de publicar.
No hay despliegue ni publicación automática de estas modificaciones locales.


## Revisión de documentos y ejemplos

Un caso nuevo comienza sin revisión. Leer las fuentes primarias para cada versión,
corregir el texto y declarar el alcance de cada fragmento extraíble:

````markdown
<!-- odoo-example: {"versions": [18], "level": "source-reviewed", "requires": "Método privado dentro de modelo autorizado; probar ACL y resultado."} -->
```python
# Aquí va el fragmento realmente revisado, con imports/prerrequisitos explícitos.
```
````

Después de revisar, registrar UN documento (no promover en masa):

```sh
python -m odoo_dev.review skills/models/odoo_orm_api SKILL.md \
  --level source-reviewed \
  --source https://github.com/odoo/odoo/blob/18.0/odoo/models.py \
  --note 'Describir APIs inspeccionadas, versiones cubiertas y límites'
```

El comando registra una declaración de revisión y el hash; no consulta la URL,
no valida APIs y no ejecuta Odoo. Incluir fuentes de TODAS las versiones declaradas
por el documento; preferir enlaces a commits inmutables. Para orientación sin código
usar `guidance-reviewed`; para integración privada no disponible,
`project-specific-unverified`. Nunca cambiar el hash para silenciar CI sin revisar.

Ejecutar `make test validate`. La validación detecta revisiones desactualizadas;
los documentos nuevos sin revisión siguen disponibles como orientación, pero su
código no se extrae. Guardar evidencia runtime en el caso (comando, versión, commit,
resultado real); actualmente el MCP no promueve automáticamente ese estado.

## Antes de usar un ejemplo en producción

Integrar en un addon de prueba con dependencias, ACL, reglas y datos de prueba.
Ejecutar instalación y actualización en cada serie soportada, pruebas funcionales,
usuarios autorizados/no autorizados y compañías. Para big data incluir reintentos,
dos workers, reconciliación, memoria y duración con un dataset representativo.
Las pruebas de sintaxis y MCP no sustituyen esta matriz. No se incluye certificación
runtime del catálogo ni se ejecutan pruebas sobre bases productivas.

## Actualizar el catálogo de addons

`skills/addon_catalog.json` es un índice curado para `find_existing_addons`.
Cada entrada describe qué evaluar y cubre solo las series con evidencia.
Para actualizar una serie, resolver el commit de su rama en el repositorio
upstream, leer el `__manifest__.py` por ese commit y registrar versión,
installable, licencia, dependencias directas y externas y SHA256 del archivo.
Usar valores literales. Un manifiesto de OCA no debe ejecutarse para leerlo.
Conservar registros no instalables para explicar el descarte. Si no se pudo
leer el manifiesto, omitir evidencia de esa serie. Revisar el README y la
implementación para mantener los términos y alcance funcional de la entrada.
Ejecutar `make test validate` después de actualizarlo. La integración de un
candidato sigue teniendo sus propias pruebas en el proyecto.
