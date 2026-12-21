---
name: odoo-debugging
description: Investigar fallos y regresiones en Odoo mediante evidencia de la serie instalada, un experimento discriminante y una prueba del comportamiento corregido.
---

# Debugging sistemático de Odoo

Tras aislar un síntoma con `odoo-dev debug`, elige `design --workflow fix`. Compara un caso sano y
otro fallido variando una sola condición. Usa el grafo inverso para probar otro consumidor del
método. Si ambos fallan igual, revisa la hipótesis antes de tocar código. Guarda el caso mínimo
como regresión.

Identificar dónde cambia el comportamiento. Una correlación o una reproducción
en otra rama da una hipótesis. Confirma la causa con un caso que falle bajo las
condiciones originales y una comprobación que distinga el arreglo de una mera
mitigación. En fallos simples basta un experimento corto.

1. **Fijar el escenario.** Registrar versión y revisión efectivas de Odoo, addon
   y dependencias, edición, PostgreSQL, compañía principal y activas, usuario
   y acción. Identificar si entra por UI, llamada RPC, cron, job, importación o
   upgrade. Capturar la primera excepción causal y comparar con un caso sano.
   Si el fallo aparece tras un cambio, [rastrear qué otros módulos lo usan](../../business/odoo_module_interaction/references/change-impact.md).
2. **Localizar el límite.** Seguir la transición relevante entre vista/acción,
   RPC, registry/MRO, ORM, PostgreSQL y servicios externos. Usar la tabla de
   [triaje](references/triage.md) para escoger la siguiente comprobación.
   Si `case_checks` sugiere un antecedente, abre solo la guía indicada y busca
   su identificador en [diagnósticos de Odoo 19](references/diagnostico-19.md)
   o [lotes y conciliación](references/lotes-y-conciliacion.md). Trata una
   serie desconocida como pendiente de verificación.
   Si aparece `local_check`, distingue el hecho verificado de la causa
   pendiente de reproducción. La [bitácora local](../../core/odoo_knowledge_maintenance/SKILL.md)
   explica el alcance del aprendizaje y sus límites.
   Para un addon OCA, leer la rama y el commit instalados, tests y correcciones
   upstream. Una propuesta de migración abierta no prueba que exista un port.
3. **Probar la hipótesis.** El campo `experiment` de `odoo-dev debug` guía el
   contraste. Escribe qué observación descartaría tu hipótesis antes de medir.
   Por ejemplo, si sospechas una multiplicación de filas en un reporte, compara
   una factura con un pago y otra con dos que sumen lo mismo. Si el saldo ya
   diverge antes de la unión, investiga el origen. Cambiar una variable. En staging usar datos mínimos
   y un entorno que no envíe correo, cobre ni entregue webhooks reales.
   Conservar la identidad del usuario, datos y contexto que activan el defecto.
   Si intervienen locks, caché o jobs, seguir el protocolo de
   [transacciones y workers](references/transactions-jobs.md). Para latencia o
   memoria, medir con el protocolo de [rendimiento](references/performance.md).
4. **Corregir y verificar.** Aplicar el cambio en la capa responsable. Conservar
   autorizaciones, invariantes del negocio y contrato transaccional. Para elegir
   pruebas, consulta [regresión y entrega](references/regression.md). El éxito
   del caso original y el nivel de validación deben quedar en el informe.

En producción, empezar por evidencia de solo lectura con alcance acotado. Si
hace falta mitigar, documentar el efecto observado y continuar la investigación.
Si la causa sigue abierta, registrar la hipótesis y la siguiente prueba útil.
Usar el [registro de investigación](references/evidence-template.md) en casos
complejos y guardar casos anonimizados mediante la
[skill de mantenimiento](../../core/odoo_knowledge_maintenance/SKILL.md).
