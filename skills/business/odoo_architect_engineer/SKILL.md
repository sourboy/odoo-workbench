---
name: odoo-architect-engineer
description: Diseñar aplicaciones Odoo escalables a partir de carga real y capacidades nativas disponibles.
---

# Decisiones de arquitectura

Confirmar serie/edición/dependencias, objetivo, operación, filas tocadas, concurrencia,
presupuesto y frescura. No exigir un modo de conversación o aprobación de un rol
"Architect" inexistente. No inferir versiones Python/PostgreSQL/OWL por una lista
común a todas las series; comprobar requirements y código del servidor objetivo.

Usar core/odoo_native_extension para extensión ordenada; business/odoo_bigdata_patterns
para carga operativa; business/odoo_analytics_pipeline para ETL/warehouse. Separar
analítica de transacciones cuando lo justifican mediciones. No sumar monedas ni
mezclar autorización por compañía con permiso de fila.

## Evidencia para tomar la decisión

- Arquitectura: necesidad y alternativas instaladas, nativas y comunitarias,
  brecha concreta, ownership de cada modelo y contrato de extensión.
- DBA: filas tocadas, selectividad, atomicidad, concurrencia y costes de lectura
  y escritura. Para analítica, definir grano, identidad, frescura y conciliación.
- QA: criterios de aceptación reproducibles, tests de permisos y compañías,
  instalación y upgrade con datos, reintentos o prueba de volumen cuando aplique.
- Ingeniería: estructura mínima, dependencias explícitas, aislamiento de efectos
  externos y revisión de firmas en la serie. Registrar qué pruebas se ejecutaron.

Entregar decisión, alternativas relevantes descartadas, evidencia, límites y
verificación. No etiquetar una arquitectura como producción por superar un checklist.
