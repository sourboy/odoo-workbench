# Auditoría de entrega del 15 de diciembre de 2026

**Resultado de las imágenes de prueba — BLOQUEADO.** Las dos copias oficiales
locales superan el umbral de la [política CI/CD](../skills/core/odoo_linting_cicd/references/security-gates.md).
Esta revisión cubre esos digests en Linux ARM64. Las etiquetas pueden haber
cambiado. Para evaluar un servidor hace falta identificar y escanear el digest
que ejecuta cada servicio en su plataforma.

| Imagen probada | Hallazgos altos | Críticos | Secretos detectados |
| --- | ---: | ---: | ---: |
| Odoo 19.0, Ubuntu 24.04 | 12 | 0 | 0 |
| PostgreSQL 17 Alpine, Alpine 3.23.4 | 72 | 1 | 0 |

- Odoo — `odoo@sha256:957d6b8a68a035154c682732780272e89b13dc3604d855bcaa2653bdea2d372b`
- PostgreSQL — `postgres@sha256:979c4379dd698aba0b890599a6104e082035f98ef31d9b9291ec22f2b13059ca`

Trivy 0.77.0, base de avisos del 15 de diciembre a las 07:15 UTC. Se cuentan
hallazgos por paquete. Un mismo aviso puede afectar varios paquetes. Trivy
informó versiones con correcciones para los hallazgos bloqueantes. La cobertura
depende del inventario reconocido, incluidas 657 entradas del SO en Odoo y
45 en PostgreSQL. La auditoría contra el registro público confirmó el bloqueo
del digest de PostgreSQL mediante el script y devolvió código 1.

El crítico aparece en la biblioteca estándar de Go 1.24.6 del ejecutable
`/usr/local/bin/gosu` incluido en la imagen de PostgreSQL. El
[aviso GO-2026-4337, CVE-2025-68121](https://pkg.go.dev/vuln/GO-2026-4337)
se refiere a `crypto/tls`. El hallazgo por versión no demuestra que el proceso
use las funciones afectadas. No hay evidencia de un incidente en producción.

## Cómo levantar el bloqueo

1. Obtener candidatos mantenidos de las series requeridas, con paquetes y
   binarios corregidos. Revisar procedencia, digest por plataforma e inventario.
   En un binario compilado, comprobar también la versión de la biblioteca de
   Go que incorpora. No modificar componentes en un contenedor en ejecución.
2. Escanear de nuevo cada digest, repetir las pruebas Odoo con el rol limitado
   y ensayar la recuperación de base y filestore. Si hay dudas sobre un aviso,
   pedir evidencia del proveedor y revisión de aplicabilidad antes de decidir.
3. Exigir esos resultados en el pipeline del proyecto que hace la promoción.
   El workflow del MCP solo controla la distribución de la biblioteca.

## Evidencia funcional y límites

En un proyecto Compose temporal aislado se instaló un addon de prueba con
Odoo 19 y PostgreSQL 17. La prueba de permisos pasó (1 de 1), el login
respondió HTTP 200 y el proceso de Odoo usó UID 100, cero capacidades efectivas,
`NoNewPrivs=1` y seccomp en modo filtro. El rol de la aplicación no disponía
de superusuario, creación de roles ni creación de bases. Se retiraron los
contenedores y volúmenes de prueba. No se certificaron PDF, rendimiento con
datos reales, upgrades, recuperación, firewall ni acceso al servidor productivo.
