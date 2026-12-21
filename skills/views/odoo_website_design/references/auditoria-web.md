# Auditoría de sitio web

Dos pasadas: una automática y estática, otra humana con la página abierta. Ninguna
aprueba la entrega por sí sola; documenta lo revisado y lo que faltó.

## Pasada automática

```bash
python3 skills/views/odoo_website_design/scripts/audit_website.py ruta/al/addon_o_tema
python3 skills/views/odoo_website_design/scripts/audit_website.py pagina_guardada.html --json
```

Lee QWeb XML, HTML, SCSS y CSS sin red ni Odoo en marcha. Omite `lib/`, `tests/`,
`node_modules/` y enlaces simbólicos. Sale con código 1 si hay un ERROR; `--no-info` oculta
las notas.

| Código | Gravedad | Qué detecta |
|---|---|---|
| `palette-contrast` | ERROR < 3:1, WARN < mínimo | Enlaces de `o_cc1`/`o_cc2` tras simular el ajuste automático de Odoo, títulos de `o_cc2` y botón de `o_cc4` |
| `link-shift` | INFO | Odoo oscurecerá los enlaces respecto a o-color-1 |
| `focus-removed` | ERROR (WARN en estilos del editor) | `outline: none` o `0` sin ninguna regla `:focus-visible` en el archivo |
| `img-alt` | WARN | `<img>` sin `alt`, `t-att-alt` ni `t-attf-alt` |
| `heading-skip` | WARN | Salto de nivel de título dentro de una plantilla o página |
| `inline-color` | WARN | Hex o `rgb()` en `style` en lugar de clases de paleta |
| `inline-handler` | WARN | Atributos `on*` que rompen una CSP estricta |
| `blank-rel` | INFO | `target="_blank"` sin `rel`; los navegadores actuales ya aplican `noopener` |
| `tabindex` | WARN | `tabindex` positivo |
| `table-overflow` | WARN | `<table>` sin `.table-responsive` alrededor |
| `gutter-overflow` | WARN | `row` con `g-5`/`gx-5` sin punto de corte |
| `external-resource` | WARN | `<script>`, `<link>` o `<iframe>` servidos desde otro dominio |
| `external-import` | WARN | `@import` remoto en SCSS o CSS |
| `reduced-motion` | WARN | Animaciones sin `prefers-reduced-motion` en el addon |

Límites: no evalúa el contraste de colores calculados por Odoo, no ve contenido creado
en el editor web (está en la base, no en el addon) y no mide rendimiento. Para revisar
una página construida en el editor, guárdala desde el navegador como HTML y pásala al
auditor.

## Pasada humana

**Primera impresión (5 segundos):** ¿se entiende qué ofrece la empresa y cuál es la
acción principal? ¿Hay una sola acción primaria visible en la primera sección?

**Jerarquía:** un `h1`; títulos que se leen como índice; texto de lectura en
columnas de 60–75 caracteres; espacio entre secciones mayor que dentro de ellas.

**Color:** acento solo en acciones y enlaces; verde, amarillo y rojo solo para
estados; secciones alternas con `o_cc1`/`o_cc2`, no con colores nuevos.

**Teclado:** recorrer con Tab. El foco se ve en todos los fondos, sigue el orden
visual y no queda atrapado en menús, modales ni carruseles.

**Móvil (375 px):** menú usable con el pulgar, botones de al menos 40 px de alto,
sin desplazamiento horizontal, formularios con el teclado adecuado (`type="email"`,
`type="tel"`).

**Formularios:** etiqueta visible por campo, campos mínimos, error junto al campo,
confirmación con siguiente paso. Nada de datos sensibles sin necesidad legal.

**Contenido:** cifras con fuente, testimonios con persona real y permiso, fechas y
precios actualizados, textos traducidos en cada idioma activo.

**Privacidad y rendimiento:** sin fuentes, scripts ni iframes de terceros que no
estén en la política de cookies; imágenes con tamaño ajustado; vídeo con póster.

**Editor web:** el equipo de negocio puede cambiar colores, fuentes y textos sin
romper la página. Si una regla SCSS bloquea el editor, se mueve a valores del tema.

## Informe

Para cada hallazgo: página, elemento, problema, impacto en el usuario, cambio
propuesto y si se resuelve en tema, plantilla o contenido. Separa lo comprobado de lo
supuesto y nombra lo que no se pudo revisar.
