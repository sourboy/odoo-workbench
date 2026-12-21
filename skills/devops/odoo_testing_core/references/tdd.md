# TDD para módulos de Odoo

La plantilla del MCP incluye un test básico de creación y seguridad. Esa
prueba es el punto de partida. Cada comportamiento nuevo exige expresar el
resultado que le importa al usuario y comprobarlo en la serie instalada.

1. **Rojo.** Escribir el caso en `tests/` e importarlo desde
   `tests/__init__.py`. Ejecutar `--test-tags /nombre_addon` en una base
   de prueba. Confirmar que el test se ejecutó y falla por la regla esperada,
   por ejemplo, permite duplicar un documento que debía ser único.
2. **Verde.** Aplicar el cambio mínimo con el ORM y las acciones nativas.
   Volver a ejecutar el caso y las regresiones próximas.
3. **Refactor.** Simplificar la implementación sin cambiar el comportamiento.
   Para un upgrade, comprobar también una base desechable con el esquema
   anterior y datos existentes.

Usar `TransactionCase` para invariantes, estados, integración de modelos y
permisos. Probar con el usuario esperado y otro sin acceso, y con compañías
separadas si hay alcance corporativo. Usar `Form` para defaults y onchanges, y
`HttpCase` o tours de la serie para una interacción real de navegador.
Mantener separados los tests rápidos y una prueba de carga reproducible con
datos representativos.

Ejemplo de secuencia en una importación. Definir una clave de origen y crear un
test que invoque dos veces el mismo caso. Debe verificar el número de registros
creados y el estado final. Validar después dos transacciones simultáneas si el
flujo admite concurrencia y una prueba de carga si el lote es masivo.

Para fallos existentes, usar la [skill de debugging](../../odoo_debugging/SKILL.md)
para aislar un caso que reproduzca el error. El
[recorrido Docker](../../odoo_infrastructure/references/docker-deployment.md)
ejecuta el addon en un entorno desechable. `validate_addon` complementa el flujo
con comprobaciones estáticas. La evidencia final incluye el número de tests
reales ejecutados y el resultado.

- [Odoo 19, tests y etiquetas](https://www.odoo.com/documentation/19.0/developer/reference/addons/testing.html)
