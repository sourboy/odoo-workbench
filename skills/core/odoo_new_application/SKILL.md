---
name: odoo-new-application
description: Crear addon Odoo con estructura mínima, manifiesto, hooks por serie y prueba de instalación/upgrade.
---

# Nuevo addon

Con `odoo-dev design "tarea" -v 19 --workflow feature` concreta el rol, la acción y el resultado
antes de generar archivos. Si Odoo o un addon compatible ya cubren el flujo, prueba esa opción. En
caso contrario, implementa primero un recorrido mínimo de extremo a extremo con una prueba que
falle y otra de denegación.

Confirmar serie, edición, dependencias y licencia del proyecto. Reusar capacidad
nativa/OCA/comunidad con la [evaluación de reutilización](../odoo_native_extension/references/reuse.md) antes de crear app. No generar carpetas vacías ni convertir licencia
propuesta en asesoría legal. Prefijo de versión corresponde a serie objetivo.
Manifest data: grupos, ACL, reglas, datos y vistas/acciones antes de menús que los
referencian. Assets solo si hacen falta. Tests se importan en tests/__init__.py;
el loader carga el paquete tests, no importarlo desde __init__ raíz.

## Crear y revisar la plantilla

`get_addon_template` ofrece una plantilla por serie con manifiesto, modelo,
ACL, aislamiento por compañía, secuencia, vistas, menú y test. Devuelve un
archivo a la vez. La CLI `scaffold-addon` escribe esos mismos archivos en una
carpeta nueva, y `validate-addon` comprueba la estructura sin cargar el addon.

Antes de añadir campos o botones, aplicar la
[guía de experiencia de usuario](../../views/odoo_user_experience/SKILL.md).
Probar el recorrido con el usuario que hará la tarea. Ajustar grupos,
permisos y vocabulario al proyecto y validar en la serie instalada.

## Hooks: firma distinta

<!-- odoo-example: {"versions": [15, 16], "level": "source-reviewed", "requires": "Exportar funciones desde __init__.py y registrar nombres en manifest; no hace migraciones de datos."} -->
```python
import logging
_logger = logging.getLogger(__name__)

def pre_init_hook(cr):
    _logger.info("Preparing analytics addon installation")

def post_init_hook(cr, registry):
    _logger.info("Analytics addon installed")
```

<!-- odoo-example: {"versions": [17, 18, 19], "level": "source-reviewed", "requires": "Exportar funciones desde __init__.py y registrar nombres en manifest."} -->
```python
import logging
_logger = logging.getLogger(__name__)

def pre_init_hook(env):
    _logger.info("Preparing analytics addon installation")

def post_init_hook(env):
    _logger.info("Analytics addon installed")
```

`from . import hooks` NO expone post_init_hook directamente en paquete. Usar
`from .hooks import post_init_hook` cuando manifest lo referencia. Post-init es
instalación, no reemplazo de scripts de upgrade. No usar ORM de modelos del nuevo
addon en pre-init antes de existir su esquema.

Prueba: -i en DB desechable y -u sobre copia compatible con datos existentes;
--test-tags /nombre_addon. Documentación RST usa sintaxis RST, no headings Markdown.
Las traducciones .po pueden formar parte de cambios; respetar flujo del repositorio.
