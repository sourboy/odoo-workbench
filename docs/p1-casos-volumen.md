# P1 · Regresiones de Odoo y ClickHouse

Ensayo local del 17 de diciembre de 2026. Los antecedentes proceden del historial de addons de Odoo 18. Se reconstruyeron mecanismos de fallo con datos ficticios. El laboratorio usó Odoo 18 Community, PostgreSQL 17.10 por socket Unix privado y ClickHouse embebido 26.11.1.1. No se conectó a producción ni importó copias de clientes.

## Cómo utilizarlo

```bash
odoo-dev plan "MemoryError al contabilizar secuencias dispersas" -v 18 --json
odoo-dev debug "Código 62 al paginar en ClickHouse" -v 18 --json
odoo-dev read business/odoo_analytics_pipeline -v 18 --reference casos-clickhouse.md
odoo-dev risk ./addons -v 18 --strict --json
```

Sustituye la serie y la carpeta por las del proyecto. En CLI y en las operaciones MCP `get_development_blueprint` y `get_debugging_plan`, `case_checks` devuelve hasta tres antecedentes relevantes. Cada uno contiene una comprobación y la referencia que conviene leer. `different_series` avisa cuando falta confirmar la serie de origen o es distinta. Una coincidencia de serie tampoco demuestra que el sistema tenga el mismo comportamiento.

## Hallazgos y límites

| Antecedente | Comprobación | Alcance |
| --- | --- | --- |
| Memoria al recalcular predecesores | El rango entre claves dispersas materializó muchas más filas que dos búsquedas puntuales expresadas como un conjunto. `orm.sparse_range` ahora exige revisar carga y conciliación. | Modelo sintético en Odoo. El fallo de memoria consta en el historial. No se agotó la RAM ni se omitió un control contable. |
| Libro mayor con páginas | Se reprodujo el error 62 en una unión con paginación incompatible. Una selección exterior con orden único devolvió dos páginas de una fila y una tercera vacía. Se comprobaron los nombres de salida. | Motor embebido. Falta ejecutar el traductor privado completo. |
| Bajas lógicas en réplica | Con versionado y marca de baja ordinaria, la suma de una compañía era 140 incluyendo la baja y 40 al excluirla después de resolver versiones. Otra compañía mantuvo 800. Se inyectaron una versión atrasada y una repetida. | Ensayo sobre ReplacingMergeTree con ese esquema específico. |
| Caída de ClickHouse | Se revisó el cambio que distingue fallos de conexión y límites de recursos. La guía exige presupuesto, corte y registro de la fuente efectiva. | Revisión de código y pruebas históricas. Pendiente inyección de fallos en el conector privado. |
| Clasificación fiscal nula | En PostgreSQL, dos ramas excluyentes para verdadero y falso sumaron 60 de una base artificial de 160. La diferencia correspondía a la fila desconocida. | Semántica de nulos. La interpretación fiscal depende del proyecto. |
| Reintentos pospuestos | En 40.000 filas dos predicados seleccionaron los mismos 1.083 trabajos. El primer plan descartó 38.917 registros. El segundo usó el índice de expresión. | Tabla temporal con un índice simplificado. No predice el plan de una cola real. |
| QWeb y pantalla estrecha | Se revisó un cambio histórico para importes largos. Una prueba separada de QWeb produjo el error de campo inexistente entre dos renderizados correctos. | El defecto de campo fue construido como control. No se atribuye ese error al portal histórico. |

## P1.1 y P1.2 · Detección y versiones

El detector anterior aceptaba un dominio literal entre mínimo y máximo sin límite. El nuevo reconoce el patrón con el mismo campo y la misma expresión de origen en `search`, `search_read` y `search_fetch`. Es un riesgo de volumen, nunca una cifra de filas afectadas. El caso disperso activó el control. No se activó en las cuatro variantes de control ni con un límite positivo literal. La muestra es pequeña y no permite estimar precisión en toda una cartera.

En las fuentes locales de `account.move`, 17 no mostró `made_sequence_gap` ni `_compute_made_sequence_gap` en el alcance comprobado. En 18 se encontraron el campo calculado almacenado y el recorrido del intervalo. En 19 se encontró el mismo nombre de método con cuerpo vacío y el campo cambió de definición. Encontrar un nombre en las fuentes no basta para recomendar un override.

Se compararon las salidas compacta y completa en los seis flujos para 17, 18 y 19. Se verificaron elecciones personalizadas y un informe que combina migración, ClickHouse y falta de memoria. En alto volumen, un fallo explícito añade reproducción al flujo automático. La selección del usuario se mantiene.

## P1.3 · Misma población, dos tamaños

Se asignó cada quinta fila a la compañía excluida. El corte fue el 90 % del ordinal máximo. Para cada ordinal positivo `i`, el importe en centavos era `100 + i % 97` con signo negativo cada trece filas. Se comparó la agregación del ORM con un rol restringido, una consulta PostgreSQL de alcance equivalente en esa tabla y datos regenerados en el motor embebido.

| Filas | Corte | Total en centavos en los tres motores | Filas materializadas por intervalo / claves | Pico Python por intervalo / claves |
| ---: | ---: | ---: | ---: | ---: |
| 2.000 | 1.800 | 178.898 | 1.600 / 2 | 1.100.774 / 16.364 bytes |
| 40.000 | 36.000 | 3.605.597 | 32.000 / 2 | 17.916.305 / 16.365 bytes |

La prueba de intervalo buscó los ordinales 1 y N−1 en la población visible completa. La conciliación utilizó el corte indicado. Son operaciones distintas. Se midieron asignaciones Python con `tracemalloc`, sin estimar RSS del worker ni memoria del servidor. Se validó equivalencia de las dos claves requeridas. Cuando el contrato pide todas las filas intermedias, la consulta puntual no es equivalente. No hay estimación de p95, concurrencia real ni latencia de replicación.

Se recuperó una segunda base con 40.000 registros y una copia del filestore. Coincidió el SHA-256 del adjunto ficticio. El servidor temporal se apagó después del ensayo.

### Control adicional de fecha contable y versión

En ClickHouse embebido, dos apuntes ficticios sumaban 150 centavos en enero.
Una corrección posterior dejó 130 para el mismo mes. Al consultar las
revisiones disponibles en el corte inicial se recuperaron los 150. Tras mover
el segundo apunte a febrero, enero quedó en 80. La prueba selecciona la
última revisión disponible de cada apunte antes de filtrar por periodo.
Este control requiere historial de revisiones y una marca de corte común.
Si la réplica solo conserva el último estado, compara instantáneas compatibles.

## P1.4 y P1.5 · Experiencia de usuario y conocimiento

Instalación y actualización de una plantilla de prueba en 18 con la prueba de acceso y compañías superada en ambas. El ORM denegó la exportación sin el grupo correspondiente. Con el grupo, el usuario pudo exportar su fila y la regla de registro impidió exportar la ajena. En Chromium se abrió la acción desde el menú, se filtró, editó, guardó y recargó el registro. Se verificó el ancho a 1.280 y 390 píxeles. La prueba de exportación se hizo por ORM. Quedan pendientes el portal de negocio, sus importes límite y la descarga completa desde su interfaz.

Dos fichas privadas relacionadas conservan las revisiones históricas fuera del paquete. Un segundo revisor automatizado contrastó el origen de los casos de secuencias, paginación y bajas. Permanecen en borrador hasta revisión humana. Las [guías de volumen](../skills/business/odoo_bigdata_patterns/references/casos-volumen.md), [ClickHouse](../skills/business/odoo_analytics_pipeline/references/casos-clickhouse.md) e [importes](../skills/views/odoo_user_experience/references/importes-grandes.md) publican solo el patrón general.

## Repetir las regresiones

Desde un entorno de desarrollo de Odoo Dev, ejecutar `python -m unittest discover -s tests -v` y `python -m odoo_dev.validate`. Los ensayos embebidos requieren un entorno de pruebas con `chdb` disponible. Se usaron `chdb==4.5.1` y `chdb-core==26.11.1` con Python 3.10. Cada prueba crea su propio directorio temporal. Para ejecutarlas en ese entorno usa lo siguiente.

```bash
ODOO_DEV_TEST_CHDB=1 python -m unittest discover -s tests -p test_clickhouse_p1.py -v
```

Sin la activación explícita, la suite omite esas cuatro pruebas. La prueba de rechazo del SQL anterior se aplica al motor 26.11. Los demás controles comparan los resultados. Estas pruebas no leen configuración de ClickHouse remoto. Los ensayos manuales de Odoo, PostgreSQL y navegador descritos arriba son independientes de la suite. Para promover un parche aún hay que probarlo contra el módulo y el candidato reales en un entorno aislado autorizado.
