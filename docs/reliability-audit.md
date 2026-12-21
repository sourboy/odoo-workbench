# Revisión de fiabilidad — 2026-12-11

## Alcance y resultado

49 skills: revisión de guías, ejemplos etiquetados por serie y adaptación de
systematic-debugging de la instalación local indicada por el usuario. La nueva
skill no depende de superpowers ni exige un número arbitrario de intentos.

Se corrigieron transiciones de vistas/modificadores, controllers json/jsonrpc,
agregaciones ORM, constraints, atributos de campos, hooks, tests/Form, OWL y cron.
Se revisaron índices, mixins, caché/flush, savepoints, permisos y reportes. Los
snippets son fragmentos con prerrequisitos, no módulos completos instalables.

Se retiraron recetas de commits/reintentos manuales, APIs inexistentes, supuestos
incorrectos de autorización SQL y umbrales universales para sustituir ORM.
La guía de adjuntos remotos requiere comprobar el proveedor y el contrato de
almacenamiento en cada instalación.
Los reportes XLSX con OCA tienen ejemplo acotado a 18, no compatibilidad inventada
para todas las ramas. Bootstrap distingue 15 y 16+ y trata estilos como heurísticas.

## Evidencia y límites

`sources.json` contiene URLs y SHA256 de snapshots de código público inspeccionados.
`review.json` contiene hashes de documentos y fuentes relacionadas. Estos hashes
detectan cambios; no prueban por sí mismos corrección ni autenticidad de un revisor.
La revisión de orientación se distingue de revisión de fuente. Las fuentes por
rama pueden avanzar: contrastar con el commit realmente instalado.

41 bloques tienen alcance por versión. Se comprueba sintaxis Python/XML y se
verifica extracción por versión, referencias, revisiones modificadas, routing y
protocolo MCP stdio. Un bloque sin revisión vigente queda fuera de extracción;
los ejemplos ilustrativos antiguos no se promueven automáticamente.

**No se ejecutaron addons contra instalaciones Odoo 15–19 ni PostgreSQL.** No hay
certificación de producción, benchmarks de millones de filas ni compatibilidad
probada con todos los addons Enterprise/OCA. Son pasos de aceptación obligatorios
al integrar una receta en un proyecto concreto.

## Habilidades por ampliar con casos reales

El catálogo ya cubre extensiones nativas, procesamiento por lotes, analítica,
seguridad, reportes y debugging. Para profundizar, priorizar casos reproducibles:
reconciliación incremental con borrados/updates tardíos; idempotencia y concurrencia
de importaciones; reportes multiempresa y multimoneda; límites de memoria XLSX;
regresiones de upgrades en módulos propios. Se incorporan como referencias de la
skill responsable antes de crear skills redundantes. No se añadieron integraciones
ClickHouse/OCA inventadas sin conocer el stack y versiones del proyecto.
