# Distribuciones empresariales

Cada página resuelve una tarea. Ordena los bloques por la pregunta que se hace el
visitante en ese momento: qué es, por qué confiar, qué obtengo, qué hago ahora.
Alterna fondos con combinaciones de color (`o_cc1` blanco, `o_cc2` gris claro) para
separar secciones sin líneas ni sombras; reserva `o_cc4`/`o_cc5` para una sola banda
de cierre.

Snippets comprobados en `website/views/snippets` de cada serie:

| Snippet | 17.0 | 18.0 | 19.0 |
|---|---|---|---|
| `s_banner`, `s_cover`, `s_title`, `s_text_block` | sí | sí | sí |
| `s_text_image`, `s_image_text`, `s_showcase` | sí | sí | sí |
| `s_three_columns`, `s_features`, `s_features_grid` | sí | sí | sí |
| `s_numbers`, `s_references`, `s_quotes_carousel` | sí | sí | sí |
| `s_comparisons`, `s_process_steps`, `s_company_team` | sí | sí | sí |
| `s_faq_collapse`, `s_tabs`, `s_card`, `s_alert`, `s_badge` | sí | sí | sí |
| `s_call_to_action`, `s_website_form`, `s_table_of_content` | sí | sí | sí |
| `s_key_benefits`, `s_cta_box`, `s_accordion` | no | sí | sí |
| `s_pricelist_boxed`, `s_numbers_list`, `s_key_images`, `s_kickoff` | no | sí | sí |

Si la serie no trae el snippet, usa la alternativa de la columna 17.

## Inicio de empresa

1. **Propuesta** — `s_cover` o `s_banner` en `o_cc1`: título de una línea, frase de
   apoyo, un `btn-primary` (acción principal) y un `btn-secondary` como mucho.
2. **Prueba social** — `s_references` (logos) o `s_numbers` en `o_cc2`. Cifras
   verificables con fuente; nada de contadores inventados.
3. **Qué resuelve** — `s_features_grid` o `s_three_columns`: tres o seis puntos con
   título corto y una frase. Iconos del mismo trazo y tamaño.
4. **Cómo funciona** — `s_process_steps` en `o_cc1`.
5. **Confianza** — `s_quotes_carousel` con nombre, cargo y empresa reales.
6. **Cierre** — `s_call_to_action` en `o_cc5` o `o_cc4` con la misma acción del
   primer bloque.

## Página de servicio o producto

`s_title` → `s_text_image` (beneficio, no característica) → `s_features` →
`s_comparisons` (planes o alternativas) → `s_faq_collapse` (objeciones reales del
equipo comercial) → `s_call_to_action`. Mantén el formulario en una página propia si
pide más de cinco campos.

## Precios

En 18–19, `s_pricelist_boxed`; en 17, `s_comparisons`. Tres opciones como máximo,
la recomendada marcada con un `badge rounded-pill` neutro, no con color de estado.
Moneda, impuestos y periodo visibles junto al importe.

## Contacto o solicitud de demo

`s_title` breve + `s_website_form` en una columna de 6–8 en escritorio. Etiquetas
visibles encima del campo, ayuda corta debajo, error junto al campo que falla y
confirmación con siguiente paso concreto. Pide solo lo que el equipo usará.

## Portal de clientes

El portal (`/my`) es una interfaz de trabajo: prioriza densidad y lectura sobre
impacto visual. Tablas con cabecera semibold en texto secundario, importes
alineados a la derecha, estado en badge legible sin color, acciones de fila al final.
Lista vacía con explicación y siguiente paso. No metas snippets de marketing.

## Proporciones y ritmo

- Anchura de lectura de 60–75 caracteres: texto en `col-lg-8` o `col-lg-6`.
- Un título `h1` por página; después `h2` por sección, sin saltar niveles.
- Espacio entre secciones mayor que el espacio dentro de cada sección.
- Imágenes con la misma proporción dentro de un bloque y `alt` descriptivo.
- En móvil, la acción principal visible sin desplazarse en la primera sección.
- Gutters: el contenedor de Odoo tiene 15 px de padding (`$grid-gutter-width: 30px`).
  `row g-5` mete márgenes de 24 px y crea scroll horizontal en móvil; usa `g-4 g-lg-5`.
- Tablas siempre dentro de `.table-responsive`, con `text-nowrap` en importes para que la
  moneda no salte de línea. Comprobado a 390 px en Odoo 19.
