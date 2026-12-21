# Regresión y entrega

Elegir la prueba según la frontera del fallo. Confirmar que se ejecutó la prueba
esperada. Un proceso con código de salida cero puede haber cargado cero tests.

| Riesgo | Prueba que lo cubre |
| --- | --- |
| Regla de negocio, cálculo o seguridad ORM | `TransactionCase` con datos explícitos. Afirmar resultado y efectos, no solo ausencia de excepción. Para seguridad probar usuario permitido, denegado y cruce de compañías. |
| Defaults, onchange o persistencia desde formulario | `Form` sobre la vista pertinente. Si el fallo depende de navegador, usar `HttpCase` y la prueba web disponible en la serie. |
| Ruta, formato de respuesta o descarga | Caso HTTP con identidad real, datos, contrato de respuesta y prueba de acceso denegado; revisar adjuntos si se guardan. |
| Instalación o cambio de datos/schema | Instalación limpia y upgrade desde el estado que usan los clientes. Comprobar XML IDs, datos existentes, dependencias y resultado tras upgrade. Para salto mayor consultar cobertura por módulo de OpenUpgrade. |
| Jobs y concurrencia | Prueba por frontera según [transacciones y workers](transactions-jobs.md), incluyendo segundo intento, efectos, rollback y conexiones independientes para coordinación real. |
| Rendimiento o reportes grandes | Presupuesto de consultas/tiempo/memoria con datos representativos y prueba de equivalencia funcional, autorización y conciliación. |

Usar el ejecutable del proyecto y revisar sus opciones. La selección
`--test-tags /addon:TestClass.test_method` permite acotar el caso en las series
cubiertas. Usar `-i` para instalación o `-u` para upgrade sobre la base de prueba
pertinente. Importar archivos de test en `tests/__init__.py`. Conservar en el registro
el comando, identificador de prueba, número ejecutado y resultado antes/después.

Usar las guías de [testing Odoo](../../odoo_testing_core/SKILL.md) y
[CI del addon](../../../core/odoo_linting_cicd/SKILL.md). En repositorios OCA,
leer los checks y configuración del repositorio en la rama destino. Los checks
estáticos, las pruebas del MCP y las pruebas runtime de un addon demuestran
cosas distintas. Si faltan Odoo, dependencias o datos para la prueba, dejar
pendiente el requisito concreto y el procedimiento reproducible.

- [Odoo 18.0, tutorial de pruebas](https://www.odoo.com/documentation/18.0/developer/tutorials/unit_tests.html)
- [OCA queue, pruebas de la rama 18.0](https://github.com/OCA/queue/blob/18.0/.github/workflows/test.yml)
- [OpenUpgrade, documentación](https://oca.github.io/OpenUpgrade/)
