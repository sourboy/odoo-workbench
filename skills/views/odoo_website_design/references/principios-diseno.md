# Principios de diseño para Odoo

Sistema propio de odoo-dev para sitios web y portales Odoo 17–19. Une prácticas
habituales de diseño de interfaces (WCAG 2.2, retícula de 4 px, tokens con nombre) con
los mecanismos nativos de Odoo: paleta `o-color`, combinaciones `o_cc`, valores del sitio
y Bootstrap. No depende de ninguna librería externa.

## Principios

- **El tema propone, el negocio decide.** Los valores por defecto viven en el tema; el
  editor web puede cambiarlos sin tocar código.
- **Una sola fuente de verdad.** Colores, radios y tipografía tienen nombre en el SCSS del
  tema. Nada de colores sueltos en plantillas. La misma regla sirve para personas y para
  agentes de IA.
- **Apariencia en variables, comportamiento en Odoo.** Para cambiar el aspecto se cambian
  variables; no se reescriben componentes de Odoo.
- **Color con significado.** Un acento para la acción. Verde, amarillo, rojo y azul solo
  para estados.
- **Accesible por defecto.** Contraste, foco y tamaño de objetivo se resuelven en el tema,
  no página a página.

## Tokens y su lugar en Odoo

| Rol | Valor | Dónde vive en Odoo |
|---|---|---|
| Superficie | `#FFFFFF` | `o-color-4` (fondo de `o_cc1`) |
| Fondo alterno | `#F4F5F7` | `o-color-3` (fondo de `o_cc2`) |
| Relleno neutro | `#E4E7EB` | `o-color-2` (fondo de `o_cc3`, botón secundario) |
| Acento | `#0067CE` | `o-color-1` (botones, enlaces, fondo de `o_cc4`) |
| Tinta e inverso | `#14171C` | `o-color-5` (títulos de `o_cc2`, fondo de `o_cc5`) |
| Texto secundario | calculado | `text-muted` / `$text-muted` |
| Borde fino | `rgba(20, 23, 28, 0.1)` | `$card-border-color` |
| Estados | Bootstrap de la serie | `$success`, `$warning`, `$danger`, `$info` |

En Odoo 17–19 cada combinación toma su fondo de la paleta: `o_cc1` usa o-color-4,
`o_cc2` o-color-3, `o_cc3` o-color-2, `o_cc4` o-color-1 y `o_cc5` o-color-5. En
`o_cc4` los botones primarios toman o-color-5: si o-color-1 y o-color-5 se parecen, el
botón desaparece. Por eso el acento y la tinta deben separarse al menos 3:1.

## Escala

- Espaciado en múltiplos de 4 px: 4, 8, 12, 16, 24, 32, 48, 64. En Odoo, clases
  Bootstrap `p-1`…`p-5`, `g-*` y los rellenos de sección de cada snippet (`pt64 pb64`).
- Radios: 4 px en piezas pequeñas, 8 px en controles, 12 px en contenedores y píldora
  para badges.
- Tipografía: 16 px para leer en el sitio público, 14 px en tablas de portal, 12–13 px
  en texto de apoyo. Títulos en 600, botones y etiquetas en 500.
- Controles de al menos 40 px de alto en el sitio público para uso táctil.
- Foco: contorno sólido de 2 px separado 2 px, solo con teclado (`:focus-visible`), en un
  color que contraste con el fondo de cada combinación.
- Movimiento: transiciones cortas (unos 150 ms, `ease-out`) y nada de animación con
  `prefers-reduced-motion: reduce`.

## Componentes sobre Bootstrap

| Pieza | Clases Odoo / Bootstrap | Regla |
|---|---|---|
| Botón principal | `btn btn-primary` | Uno por bloque. Color de acento; texto calculado por Odoo. |
| Botón secundario | `btn btn-secondary` | Relleno neutro, mismo radio y altura que el principal. |
| Acción terciaria | `btn btn-link` o `btn btn-outline-secondary` | Nunca para la acción principal. |
| Badge | `badge rounded-pill` + `text-bg-*` (18+) o `bg-*` | 12 px, peso 500; color de estado solo si es estado. |
| Aviso | `alert alert-*` / snippet `s_alert` | Fondo suave del estado, título breve y una acción como mucho. |
| Tarjeta | `card` / snippet `s_card` | Borde fino, radio 12 px, sin sombra salvo que flote. |
| Pestañas | `nav nav-tabs` o snippet `s_tabs` | Activa en 600 con indicador inferior; inactivas en texto secundario. |
| Tabla | `table` dentro de `.table-responsive` | Cabecera en 600 y texto secundario, importes a la derecha con `text-nowrap`. |

`text-bg-*` existe desde Bootstrap 5.2: en Odoo 17 (Bootstrap 5.1.3) usa `bg-*` con la
clase de texto adecuada.
