---
name: odoo-website-design
description: Diseñar, tematizar y auditar sitios web y portales Odoo 17–19 con un estilo empresarial propio, usando paletas, valores de tema, snippets y Bootstrap nativos.
---

# Sitios web Odoo con criterio de diseño

Sistema de diseño propio del ecosistema odoo-dev: tokens con nombre, reglas de
componente, distribuciones y criterios de accesibilidad montados sobre lo que Odoo ya
trae. El sitio web usa QWeb, Bootstrap 5 y snippets; no hace falta una librería de
componentes aparte. Owl solo entra si falta una interacción que Odoo no ofrece,
siguiendo `views/odoo_owl_frontend`.

Antes de diseñar, fija **audiencia, tarea principal de la página, acción esperada y
prueba de éxito** (por ejemplo, solicitud de demo enviada). Una página, una acción
principal. Todo lo demás es secundario y se ve secundario.

1. **Tokens en el tema, no en la página.** Colores en `$o-color-palettes` (o-color-1
   a 5), tipografía, radios y botones en `$o-website-values-palettes`. Los valores
   que el usuario elija después en el editor web siguen ganando: el tema queda
   editable por negocio sin tocar código.
2. **Color con significado.** Un acento para la acción principal; éxito, aviso y
   error solo para estados. Sin hex en estilos inline ni en plantillas: usar
   `o_cc o_ccN`, `bg-o-color-N`, `text-o-color-N` y clases Bootstrap.
3. **Densidad y ritmo.** Espaciado en múltiplos de 4 px, secciones con `pt64 pb64`
   o equivalentes del snippet, títulos semibold, texto de lectura a 16 px en sitio
   público y 14 px en tablas de portal.
4. **Componentes sobrios.** Botones con radio 8 px y peso 500, primario sólido y
   secundario neutro; tarjetas con borde fino y radio 12 px; badges en píldora;
   avisos con fondo suave del estado. Sombras solo para elevar algo flotante.
5. **Accesibilidad no negociable.** Contraste 4,5:1 en texto, foco visible de 2 px
   con desplazamiento, `alt` en imágenes, jerarquía de títulos sin saltos y
   movimiento reducido respetado.

Aplicación paso a paso:

- [Principios de diseño para Odoo](references/principios-diseno.md): tokens,
  escala y reglas de componente.
- [Tema del sitio web 17–19](references/tema-website.md): addon o tema, SCSS
  listo para copiar, fuentes locales y marca del backend opcional.
- [Distribuciones empresariales](references/distribuciones.md): páginas de
  inicio, servicio, precios, contacto y portal con snippets disponibles por serie.
- [Auditoría de sitio](references/auditoria-web.md): lista de revisión y
  `scripts/audit_website.py` para addons o páginas HTML guardadas.

Antes de entregar: ejecutar el auditor, revisar la página en móvil, con teclado y
en modo de edición del sitio, y confirmar que el editor web sigue permitiendo
cambiar colores y fuentes. El auditor es estático y heurístico: no sustituye una
prueba con usuarios ni una medición de rendimiento real.
