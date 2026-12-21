---
name: odoo-native-extension
description: Construir aplicaciones, módulos y reportes integrados en Odoo, priorizando configuración y extensión declarativa antes de sobrescribir métodos.
---
# Desarrollo nativo de Odoo

Antes de extender un método verifica el addon que lo aporta, firma y herencias efectivas. Busca el
consumidor en el grafo y prueba el contrato original con el addon activado y desactivado. Si la
referencia solo aparece en documentación externa, márcala sin verificar hasta consultar el código
de la serie.

Confirmar serie del servidor, edición, módulos instalados y objetivo. El manifiesto
es una pista: un addon con versión 1.0 no identifica la serie del servidor.

## Orden de decisión

1. Revisar funcionalidad instalada, Odoo nativo, OCA y comunidad con el
   [flujo de reutilización](references/reuse.md). Registrar brechas verificadas
   antes de proponer un addon nuevo.
2. Configurar acciones, dominios, filtros, permisos y vistas existentes.
3. Añadir campos con `_inherit` sin redefinir métodos; vistas heredadas con XPath estable.
4. Crear un modelo propio si el concepto tiene ciclo de vida distinto. Separar
   integración, lógica operativa y reporting en addons solo cuando tengan dependencias distintas.
5. Usar hooks existentes. Si hace falta un override: documentar por qué no bastan
   las opciones anteriores, verificar firma en la serie y preservar `super()`,
   recordsets, retornos y efectos. Nunca copiar el cuerpo de un método core ni monkeypatch.

`_inherit` no implica sobrescribir funciones. Evitar todos los overrides a cualquier
costo tampoco es un objetivo: no sustituir una extensión pequeña por lógica duplicada.

## Entregables

- Mapa de modelos y dependencias; no duplicar partner, producto, compañía o contabilidad.
- Manifest, imports, ACL, reglas, vistas/acciones/menús y datos con XML IDs propios.
- UI mediante formulario/lista/búsqueda/pivot/gráfico y widgets nativos; OWL solo
  cuando esas vistas no satisfacen la interacción, sin copiar el cliente web.
- Pruebas de comportamiento, permisos, compañía, instalación y actualización en serie objetivo.
- Si hay volumen: filas tocadas, consultas, memoria, tiempo y reintentos medidos.

## Reportes

Usar agrupación ORM y pivot/graph para análisis simple; QWeb para documentos acotados;
OCA report_xlsx compatible para Excel. Para reporting SQL, definir grano, identidad
estable, moneda, compañía, ACL de lectura y reglas del modelo de reporte. Las reglas
de modelos fuente no se heredan automáticamente. No sumar importes de distintas
monedas sin política explícita. Un reporte histórico debe indicar fecha de corte.

Consultar [references/cases.md](references/cases.md) para decisiones de diseño.
