---
name: odoo-task-generation
description: Descomponer cambios Odoo desde evidencia y criterios verificables, sin inventar causas de rendimiento.
---

# Tareas implementables

Genera etapas con `odoo-dev design "tarea" -v 19 --json`. Conserva el orden acordado y revisa
`pendiente` por separado. Para cada incremento registra hipótesis, ejemplo que debería fallar,
cambio mínimo y resultado al repetirlo. Reabre la etapa si contradice una prueba de otro módulo.

Consulta los [flujos elegibles y sus controles](references/development-workflows.md). Usa `odoo-dev workflow` para mostrar la recomendación, la selección y los pasos personalizables.

Confirmar objetivo y versión, localizar modelo/acción actual y medir si el problema
es rendimiento. No afirmar que action_confirm es O(n²) sin perfil. Considerar
configuración/extensión nativa y alternativa solo si cambia la decisión; no exigir
tres diseños para cada ajuste pequeño.

Una tarea concreta contiene comportamiento antes/después, archivos responsables,
dependencias, criterio de aceptación y verificación adecuada. Para big data incluir
filas tocadas, p95/memoria/consultas, concurrencia y frescura. Fijar presupuestos del
proyecto, no 100ms/10K como ley universal.

No sustituir confirmación de venta por crear stock.move a mano; no desactivar
tracking y prometer "reactivarlo después" recuperando mensajes perdidos. Cambios de
schema/datos necesitan migración y recuperación; revertir Git no basta. Evitar
assertExecutionTime inventado: medir con reloj monotónico en benchmark controlado.

## Cuestionar el diseño antes de implementar

Usa `challenge` de `odoo-dev plan` o `get_development_blueprint`. Resuelve la
pregunta con los requisitos, fuentes y configuración disponibles. Si quedan dos
interpretaciones con consecuencias distintas, formula una pregunta y explica
qué opción recomiendas. Si una acción nativa satisface el criterio, conserva la
configuración y su prueba. Evita crear un addon únicamente para cumplir el plan.

1. Elige una operación observable y el ejemplo más pequeño que contradiga el
   diseño. Una factura con dos pagos puede repetirse al unir líneas. Antes de
   cambiar la consulta, fija saldo, moneda, fecha de corte y rol.
2. Demuestra el fallo desde la acción, reporte o interfaz pública. Si la prueba
   falla por una dependencia ausente, corrige el entorno antes de atribuir la causa.
3. Cambia lo mínimo, repite el caso y comprueba que una compañía ajena sigue
   excluida. Simplifica únicamente con el comportamiento protegido. Para un segundo
   requisito, inicia otro ciclo. En una revisión de solo lectura entrega la prueba
   propuesta sin modificar el módulo.
4. Al repartir trabajo autorizado, da a cada revisor un contrato distinto con
   entradas, ficheros, límite y salida. Reconcilia las discrepancias con una prueba
   reproducible. Una misma IA repasando su trabajo no acredita revisión independiente.
