# Ingeniería asistida en Odoo Dev

Revisión del 17 de diciembre de 2026 · [Manual](manual-de-uso.md) · [Mantenimiento](maintenance.md) · [Controles de entrega](installation-and-delivery.md)

## Decisión

Conservar un motor Python compartido por CLI y MCP. Antes de invertir en código, contrastar una solución más simple. Después, usar el cambio real para elegir pruebas. Guardar las lecciones reproducibles por proyecto y por versión. La CLI funciona sin un modelo conectado. Las nuevas operaciones locales no añaden herramientas a las 31 que se anuncian por MCP.

**Ejemplo de aceptación.** Un cambio de nombre de campo pasa la prueba del módulo que lo define. El reporte QWeb de otro equipo todavía usa el nombre anterior. El resultado útil es identificar el consumidor, señalar el archivo, proponer la prueba de renderizado y mantener la entrega bloqueada hasta resolver la incompatibilidad. Contar cuántos agentes están de acuerdo aporta poco en este caso.

## Comparación reproducible

Se descargaron instantáneas de los tres repositorios y el texto de LLM Wiki. Se inspeccionaron los flujos indicados, sus entradas, sus puntos de decisión y sus salidas. La revisión fue selectiva. No se ejecutaron sus instaladores, comandos internos, automatizaciones ni sesiones de navegador. Las adaptaciones se escribieron para este proyecto.

| Fuente y revisión | Qué merece conservarse | Qué ya existía en Odoo Dev | Adaptación y límite |
| --- | --- | --- | --- |
| [gstack · Garry Tan](https://github.com/garrytan/gstack/tree/f734b468a282d88cbfe40612012b2e78b6dfe342) | Cuestionar alcance, revisar diferencias y separar QA de reparación. Véanse [plan-eng-review](https://github.com/garrytan/gstack/tree/f734b468a282d88cbfe40612012b2e78b6dfe342/plan-eng-review), [review](https://github.com/garrytan/gstack/tree/f734b468a282d88cbfe40612012b2e78b6dfe342/review) y [qa-only](https://github.com/garrytan/gstack/tree/f734b468a282d88cbfe40612012b2e78b6dfe342/qa-only). | Comparación de árboles, análisis de referencias y un control de entrega separado. | Convertir los riesgos en acciones y resultados esperados. Nunca reutilizar sesiones personales, desplegar o aprobar el trabajo desde el plan. |
| [pstack · Lauren Tan](https://github.com/cursor/plugins/tree/21fd23b108e61ccfbc99f48a07a3168dbec8e052/pstack) | Buscar qué refutaría una afirmación, seguir consumidores fuera del diff y proteger el contexto. Véanse [interrogate](https://github.com/cursor/plugins/tree/21fd23b108e61ccfbc99f48a07a3168dbec8e052/pstack/skills/interrogate) y [blast-radius](https://github.com/cursor/plugins/tree/21fd23b108e61ccfbc99f48a07a3168dbec8e052/pstack/skills/blast-radius). | Dependencias transitivas, evidencias y clasificación de riesgos. | Cada hipótesis tiene un contraejemplo o un control. Las coincidencias estáticas siguen siendo candidatos. La ayuda de otro agente se solicita por alcance y presupuesto. |
| [Skills for Real Engineers · Matt Pocock](https://github.com/mattpocock/skills/tree/61703f8f71d668e40369940cc95e0d758d02e67b/skills/engineering) | Preguntas que cambian una decisión, [TDD por comportamiento](https://github.com/mattpocock/skills/tree/61703f8f71d668e40369940cc95e0d758d02e67b/skills/engineering/tdd) y [diagnóstico reproducible](https://github.com/mattpocock/skills/tree/61703f8f71d668e40369940cc95e0d758d02e67b/skills/engineering/diagnosing-bugs). | Flujo elegible, fuentes locales y laboratorio opcional. | Un ciclo corto por comportamiento visible del operador. Evitar entrevistas si el repositorio ya da la respuesta. Comprobar tanto el caso defectuoso como uno sano. |
| [LLM Wiki · Andrej Karpathy](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) | Separar fuentes, síntesis y reglas. Buscar por índice y revisar enlaces y contradicciones. | Existían plantilla de caso, referencias, revisión con huella y catálogo privado. | Fichas JSON comunes a CLI y MCP, índice Markdown bajo demanda, historial mediante Git del equipo. La búsqueda incluye solo la serie pedida y el estado declarado `validated`. La revisión semántica sigue siendo humana. |

Las tres instantáneas de repositorio incluían licencia MIT. LLM Wiki se usó como descripción de un patrón. Huella SHA-256 del texto consultado · `dc3efe98ae62f23dd08acad13aba2e95287beb20b6bec2f4af0423557fe37401`. El material externo de esta revisión está en `dist/research/`, directorio local descartable que se elimina al limpiar artefactos. Los enlaces fijan las revisiones de repositorio. El funcionamiento del producto no depende de esas descargas.

## P0 implementado

| Momento y responsable | Entrada mínima | Resultado verificable | Cuándo parar |
| --- | --- | --- | --- |
| Diseño · desarrollador y analista | Serie, objetivo, rol, acción existente, restricciones del equipo | `plan` o `get_development_blueprint` devuelve `challenge` con pregunta, alternativa, contraejemplo y ciclo de prueba | Una opción nativa satisface el requisito o falta una decisión que cambia permisos, datos o alcance |
| Diagnóstico · autor del cambio | Incidente anonimizado, primera excepción, revisión y caso sano | `debug` o `get_debugging_plan` incluye `experiment` con control, refutación y límite | No hay reproducción ni señal medible. Documentar incertidumbre y siguiente medición |
| Implementación · responsable del addon | Disparador, resultado esperado y prueba que falla por la razón prevista | Cambio mínimo que pasa la misma prueba y conserva el caso sano | Si cambia el contrato, revisar primero quién consume el dato |
| Revisión · QA y responsables de consumidores | Árbol actual, base real, fuentes de la serie y datos representativos | `preflight` o `review_odoo_change` devuelve `acceptance_cases`, hasta ocho comprobaciones pendientes | Sin entorno o sin permisos, informar qué falta. El listado jamás firma evidencia |
| Aprendizaje · mantenedor | Problema, revisión, decisión, limitaciones y resultado reproducible | `wiki new/check/index/search` y `get_case_template` comparten esquema. La CLI escribe únicamente al crear una ficha nueva | Retirar información sensible y descartar conclusiones que la evidencia no sostenga |
| Entrega · CI protegido y revisor | Candidato, artefacto, pruebas reales, recuperación y auditoría | Se conserva la política existente de `gate` y el conjunto completo de `required_evidence` | Bloquear si la evidencia es incompleta o pertenece a otra revisión |

### Criterios por flujo

| Flujo | Intento de refutación en Odoo | Evidencia que cambiaría la decisión |
| --- | --- | --- |
| `feature` | Un operador resuelve el caso con un filtro favorito y una acción existente | Recorrido con el rol real. Si cubre el requisito, documentar la configuración y omitir el addon |
| `fix` | El arreglo solo oculta el síntoma al elevar permisos | Prueba que falla en la revisión de partida, pasa en la candidata y sigue rechazando el acceso indebido |
| `report` | Dos pagos sobre la misma factura duplican la suma o un reverso cruza el corte | Renderizado del consumidor, conteo, totales por moneda y compañía y prueba de denegación |
| `bigdata` | Una recomputación se expande al histórico o el mismo lote duplica datos | Filas tocadas, tiempo, memoria pico, consultas, bloqueos y conciliación antes y después con la misma distribución |
| `migration` | Un campo o método existe solo en origen. Un segundo intento pierde una relación | Dos árboles de fuentes, copia recuperable, comparación de contratos, saldos y adjuntos tras ensayo |
| `release` | El pipeline acepta evidencia de otra compilación | Control negativo en CI aislado. Verificar que el artefacto equivocado quede bloqueado |

### Ejercicio para el equipo de contabilidad

1. Seleccionar una base anonimizada y un mismo corte temporal. Definir compañía A visible y B restringida, monedas y política de redondeo. Anotar el presupuesto de memoria y el tiempo de respuesta admitido por el equipo.
2. Preparar una factura con dos pagos parciales, otra con un pago por la misma suma y un reverso posterior al corte. Calcular el saldo esperado de cada una a partir de la fuente autorizada.
3. Comparar la acción nativa con el reporte propuesto. Si hay ClickHouse, fijar la misma marca de sincronización y conciliar además altas tardías, correcciones y duplicados. Verificar autorización antes de entregar el agregado.
4. Si el fallo es memoria, aislar si crece al leer, agrupar, renderizar o exportar. Registrar tamaño total y filas realmente tocadas. Evitar lanzar una recomputación completa para investigar en producción.
5. Probar un cambio por vez. Repetir con iguales roles y distribución. Si hay trabajos reanudables, interrumpir en la copia, repetir el último lote y verificar que cada efecto se aplicó una vez.
6. Abrir el reporte desde el menú y probar también el módulo dependiente. Guardar revisión, comandos, resumen de métricas y ubicación de evidencia anonimizada. Una observación de otro proyecto solo aporta una hipótesis.

## Plan de evolución y verificación

El [piloto P1 de volumen y ClickHouse](p1-casos-volumen.md) documenta lo comprobado el 17 de diciembre y los límites de las pruebas sintéticas. La tabla conserva los criterios previstos para completar la validación sobre copias autorizadas de los módulos reales.

| Orden | Área y trabajo concreto | Dependencias | Criterio de salida y recuperación |
| --- | --- | --- | --- |
| P1.1 | QA prepara tres cambios históricos anonimizados. Un cambio compatible, otro que rompe un QWeb y una recomputación que agota memoria. Reservar un caso de control sin contarle el defecto al evaluador. | Acceso autorizado a las revisiones y al resultado conocido | Medir fallos detectados, omisiones y alarmas falsas. Incorporar cada omisión reproducida como una prueba del motor. Conservar la versión anterior para comparar |
| P1.2 | Arquitectura y desarrollo prueban los seis flujos con consultas en español, tareas ambiguas y preferencias del equipo. Comparar plan breve y completo. | P1.1 y fuentes de 17, 18 y 19 | Registrar serie, decisión y evidencia. Ninguna afirmación de API sin fuente o prueba. Si una heurística empeora un caso, reducirla y conservar el contraejemplo |
| P1.3 | DBA reproduce el ejercicio de cobranza en dos tamaños representativos. Medir ORM, consulta acotada y almacén analítico solo si está aprobado en ese proyecto. | Datos aislados, presupuesto operativo, corte y reglas de acceso | Cuadrar cantidades y permisos antes de optimizar. Rechazar mejoras de tiempo que incumplan integridad o memoria. Ensayar restauración de base y filestore |
| P1.4 | QA funcional registra el recorrido de menú, filtros, permisos, exportación y reapertura en pantalla estrecha. Vincular evidencias al artefacto. | Entorno de pruebas autorizado por serie, usuarios de prueba y dependencias | Repetir instalación y actualización con consumidores. Si hay fuga entre compañías, bloquear la salida y conservar la reproducción anonimizada |
| P1.5 | Mantenedor revisa dos casos reales por pares. Enlazar los relacionados y retirar el que deje de aplicar. Convertir una lección estable en prueba y referencia de la skill adecuada. | Repositorio privado con historial y revisión humana | Buscar por serie y revisión, comprobar que el caso retirado desaparezca de la búsqueda y que exista trazabilidad hasta la fuente |
| P2 | Automatizar únicamente lo que los pilotos demuestren repetitivo. Evaluar detección de contradicciones y caducidad por revisión, más series y control de cobertura de QA. | Resultados de P1, fuentes disponibles y responsables | Medir contra casos reservados. Conservar el flujo manual si se pierde trazabilidad o aumenta el coste sin mejorar la detección |

## Presupuesto y reparto entre agentes

- Para una duda concreta, una consulta breve y la referencia pertinente. Evitar enviar todo el catálogo o el mismo resultado por CLI y MCP.
- Para un cambio entre módulos, separar diseño y QA cuando haya autorización y capacidad. Entregar al primero el comportamiento y las fuentes. Al segundo, el diff, la serie y el resultado esperado. Evitar que ambos reescriban los mismos archivos.
- El responsable integra los hallazgos, exige una reproducción y mantiene las discrepancias sin resolver como pendientes. Para datos sensibles o riesgo alto se necesita la revisión independiente que exija el equipo.
- En esta iteración se usaron dos subagentes económicos. No hay creación automática de agentes, llamadas a modelos, telemetría o gasto de API dentro de la nueva CLI. Para comparar coste, medir bytes o tokens del resultado y cuota real antes y después de tareas equivalentes. Un porcentaje de cuota compartida no identifica el coste individual.

## Cómo repetir la verificación del motor

Desde el checkout instalado con los extras de desarrollo y MCP, ejecutar `python -m unittest discover -s tests -v` y `python -m odoo_dev.validate`. En particular, `tests/test_mcp.py` abre una conexión real por stdio y compara dos árboles sintéticos con un consumidor QWeb desactualizado. `tests/test_wiki.py` prueba aislamiento de series, revisión, borradores, enlaces y escritura exclusiva. `tests/test_deliberation.py` y `tests/test_acceptance.py` cubren los flujos y la selección de comprobaciones.

Estas pruebas verifican el motor, su transporte y sus contratos. El comportamiento del addon bajo carga, las cifras contables y la recuperación siguen dependiendo de los ensayos en Odoo y PostgreSQL del proyecto.
