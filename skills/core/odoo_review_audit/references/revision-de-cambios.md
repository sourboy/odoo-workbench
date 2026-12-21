# Cómo revisar con IA un cambio antes de entregarlo

El desarrollador debe poder repetir cada comprobación. Pide a la IA que señale las dudas antes de escribir código y que vuelva a revisar el resultado. El mismo criterio aplica a un parche humano.

## Antes de programar

- Identifica el fallo o requisito, el ejemplo que lo reproduce y quién puede ejecutar la operación. Define un resultado medible y una prueba que falle con la versión anterior.
- Registra el commit de partida y las revisiones de Community, Enterprise y OCA. Confirma serie y edición del servidor. Una carpeta o un manifiesto aislado no acredita lo que hay instalado.
- Busca una opción nativa y alternativas mantenidas con `odoo-dev reuse "tarea" -v 18`. Verifica la licencia, la rama y las dependencias directamente en la fuente.
- Para comprobar una propuesta concreta, usa por ejemplo `odoo-dev verify -v 18 --addon account --model account.move --method action_post --json`. Abre la definición encontrada, revisa argumentos, retorno, herencia y permisos. Si la implementación depende de otro addon, confírmalo en `depends`. Para código dinámico, comprueba el registro real en un entorno aislado. Nunca inventes un sustituto para que desaparezca un aviso.

## Con el cambio escrito

En una copia Git, ejecuta `odoo-dev preflight ./addons -v 18 --base HEAD --json` antes del commit. Para una rama usa el commit de inicio real. Para dos copias independientes usa `--before RUTA_ANTERIOR`. En el asistente MCP la operación equivalente es `review_odoo_change` con `project_path`, `odoo_version` y `previous_path`. La IA debe leer el diff y los archivos de contexto, incluidos los nuevos sin seguimiento.

1. Revisa los contratos. Contrasta cada campo y método con la fuente del candidato. En XML revisa modelo, identificadores, botones y XPath contra la vista final. En JS comprueba assets y registro Owl. En permisos prueba un usuario autorizado y uno denegado. En SQL comprueba reglas de registro, compañías, parámetros y coherencia de caché.
2. Intenta demostrar que el cambio falla. Prueba dos compañías, cero y varios registros, valores extremos, concurrencia y segunda ejecución. Prueba también el reporte o la integración que consume el campo. Busca consumidores fuera de la carpeta analizada.
3. Sigue `impact_chains`, `references` y `reports`. Que exista una referencia solo identifica una revisión necesaria. Que no aparezca ninguna coincidencia no excluye otro consumidor dinámico.
4. Corrige la causa y repite contra la misma base. Conserva la prueba de regresión y contrasta la huella del código final. Si el código cambia después, renueva las evidencias.

**Ejemplo de alto volumen.** Una IA propone almacenar un saldo computado en apuntes contables. Revisa el campo, sus dependencias y cómo se instalaría sobre datos existentes. Con `--workflow bigdata --record-count 20000000`, el volumen declarado es una hipótesis que debe medirse. Ensaya el plan en una copia representativa, mide filas modificadas, memoria pico, latencia, locks y consultas. Si hace falta, separa el cambio de esquema del llenado histórico, usa lotes reanudables y prueba interrupción y reintento. Concilia el mismo corte por compañía, moneda y fecha contra PostgreSQL y ClickHouse. Si falla la conciliación, detén la entrega.

## Informe que debe recibir el desarrollador

| Resultado | Evidencia a presentar |
| --- | --- |
| Comprobado en fuente | Serie, revisión, proveedor, archivo y línea de la definición y de su uso. |
| Fallo reproducido | Condiciones, pasos, resultado observado, daño posible, corrección y prueba de regresión. |
| Riesgo pendiente | Qué se sospecha, por qué, cómo comprobarlo y qué hace falta para descartarlo. |
| Probado en ejecución | Base de ensayo, versión observada, módulos, instalación o actualización, número de pruebas y referencia al resultado. |
| Decisión de entrega | Qué controles faltan, quién revisa el cambio y cómo restaurar base y filestore si falla. |

`preflight` examina código sin importarlo. Un código de salida 0 indica que terminó sin bloqueos estáticos de su alcance. Devuelve siempre `release_status=blocked` y `runtime_validation=not-run`. Las llamadas dinámicas, las firmas invocadas, los datos reales y los servicios externos necesitan pruebas adicionales. Si aparece un error de análisis, corrige el alcance antes de afirmar que está limpio.

Exige instalación y actualización para los módulos afectados, revisión independiente, permisos, restauración ensayada, auditoría del artefacto y pruebas de staging. Usa `odoo-dev gate` en un pipeline protegido con evidencia firmada por el verificador de confianza. La IA que genera el cambio no puede ser ese verificador. Evita que un job de código sin revisar reciba la clave. El servidor de destino debe aceptar solo el mismo artefacto validado. La herramienta no intercepta un despliegue manual.

## Qué se tomó de otras herramientas

Las fichas públicas de [Odoo developer](https://chatgpt.com/g/g-XIaMKD1pe-odoo-developer) y [Odoo Developer v17,18,19](https://chatgpt.com/g/g-6947a55edf0c81918f3e9b51265682ea-odoo-developer-v171819) ayudaron a seleccionar escenarios de diagnóstico, migración y revisión. No se tuvo acceso a sus instrucciones internas ni se usaron sus afirmaciones como prueba técnica. No envíes fuentes privadas a esos servicios.

El método de revisar primero las reglas y luego buscar casos de fallo se inspira en la [guía abierta de revisión de Odoo](https://github.com/odoo/odoo/blob/20.0/skills/odoo-review/SKILL.md). Se utiliza como técnica de revisión. Para una API de 17, 18 o 19 manda el código de la revisión de destino. La separación entre información consultable y acciones sigue la [documentación de agentes de Odoo](https://www.odoo.com/documentation/19.0/applications/productivity/ai/agents.html).

## Volver a probar lo que podría romperse

En `preflight` y `review_odoo_change`, `acceptance_cases` contiene propuestas
pendientes. Prioriza las que contradigan la promesa del cambio. La muestra de
nombres es breve. Lee `impact_chains`, `references`, `reports`, `ui_files` y
`required_evidence` para determinar la cobertura completa. Un consumidor de un
campo puede ser otra acción, una vista o un job sin reporte.

Por cada prueba que sí ejecutes, registra revisión, serie, rol, pasos, esperado,
observado y referencia al artefacto anonimizado. Ante discrepancias, repite en la
base de comparación y separa defecto introducido, defecto previo y resultado
inconcluso. Si solo estás revisando, informa el hallazgo antes de modificar nada.
Comprueba que manual, menús, permisos e instrucciones de recuperación coincidan
con el cambio. Un caso de la wiki sirve para localizar una prueba histórica.
La evidencia del candidato se obtiene por separado en CI.
