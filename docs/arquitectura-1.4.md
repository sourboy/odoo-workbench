# Motor de operaciones de Workbench 1.4.0

La terminal, Textual, el panel y la API delegan las operaciones compartidas en `src/odoo_dev/operations`. Cada interfaz conserva la navegación y el formato de salida. El nivel del menú cambia las ayudas y las opciones visibles. El rol de acceso determina los permisos.

| Módulo | Responsabilidad |
| --- | --- |
| engine | Registra 17 operaciones. Valida argumentos, canal y permisos antes de invocar cada función. |
| context | Identifica el proyecto y resuelve el destino de creación. |
| analysis | Coordina inventario, revisión, seguridad, estilo, dependencias e impacto. El panel reutiliza la misma revisión de seguridad. |
| delivery | Combina los resultados y las huellas del código para informar del estado de entrega y las evidencias pendientes. |
| extensions | Prepara la vista previa de actualizaciones y conserva las huellas esperadas para comprobarlas al aplicar. |
| website | Localiza el analizador web incluido en el paquete. |

## Cómo añadir una operación

1. Implementa una función que devuelva datos y que se pueda probar sin pantalla. Evita dependencias de los adaptadores de presentación.
2. Regístrala en `engine.CATALOG`. Por defecto solo está disponible localmente. Usa `query=True` para consultas y declara en `local_only` toda opción que pueda exportar, acceder a la red o ejecutar herramientas externas.
3. Usa `engine.read` desde los adaptadores de consulta y `engine.execute` desde los comandos locales. Para escrituras comprueba los permisos y distingue la vista previa de la aplicación. La lista pública de la API se mantiene por separado. Registrar una operación interna no la publica en MCP.
4. Compara los resultados del motor y sus interfaces en `tests/test_operations.py`. Incluye argumentos rechazados y casos sin fuentes disponibles. Comprueba el paquete instalado desde otra carpeta con un directorio personal vacío.

Ejecuta las pruebas de contrato desde la raíz con `python -m unittest discover -s tests -p test_operations.py`. Una revisión estática no acredita que las pruebas de un módulo se hayan ejecutado en Odoo.
