# Tema del sitio web en Odoo 17–19

Revisado en `website/static/src/scss/primary_variables.scss`,
`website/static/src/scss/secondary_variables.scss`, el editor de color de cada serie y el
tema de prueba `theme_test_custo` de `odoo/design-themes` (17.0, 18.0 y 19.0). Las claves
de `$o-base-website-values-palette` son las mismas en las tres series; 18 añade
`uploaded-local-fonts`.

## Cómo resuelve Odoo los valores

1. `$o-base-website-values-palette` trae los valores base (casi todos `null`).
2. El tema o addon fija su paleta en `$o-website-values-palettes`.
3. Lo que el usuario cambia en el editor web (`$o-user-website-values`) se mezcla al
   final y gana.

Consecuencia: el preset es un punto de partida editable. No uses `!important` ni CSS
directo para algo que tenga clave de valor del sitio: el editor dejaría de controlarlo.

## Addon o tema

- **Addon normal** (`website_brand_*`, depende de `website`): registra los SCSS con la
  clave `assets` del manifiesto y aplica a todos los sitios de la base. Opción simple
  para una empresa con un sitio.
- **Tema** (`theme_*`): `theme_test_custo` registra sus SCSS con registros `<asset>` en
  `data/ir_asset.xml` (`web._assets_primary_variables` y, con `directive="prepend"`,
  `web._assets_frontend_helpers`). Útil si el tema debe poder elegirse por sitio.

Manifiesto del addon normal (ajusta la versión a la serie):

```python
{
    'name': 'Website Brand (estilo empresarial)',
    'version': '19.0.1.0.0',
    'author': 'Tu empresa',
    'category': 'Website',
    'depends': ['website'],
    'assets': {
        'web._assets_primary_variables': [
            'website_brand_empresarial/static/src/scss/primary_variables.scss',
        ],
        'web._assets_frontend_helpers': [
            ('prepend', 'website_brand_empresarial/static/src/scss/bootstrap_overridden.scss'),
        ],
        'web.assets_frontend': [
            'website_brand_empresarial/static/src/scss/website.scss',
        ],
    },
    'license': 'LGPL-3',
}
```

## `primary_variables.scss`

```scss
// Preset empresarial de odoo-dev. Valores editables desde el editor web.
$o-color-palettes: map-merge($o-color-palettes, (
    'empresarial': (
        'o-color-1': #0067CE, // acento de marca: botones, enlaces, fondo de o_cc4
        'o-color-2': #E4E7EB, // relleno neutro: botón secundario, fondo de o_cc3
        'o-color-3': #F4F5F7, // fondo alterno: secciones o_cc2
        'o-color-4': #FFFFFF, // superficie: fondo de o_cc1
        'o-color-5': #14171C, // tinta e inverso: títulos de o_cc2, bloques o_cc5

        'menu': 1,
        'footer': 2,
        'copyright': 2,
    ),
));
$o-selected-color-palettes-names: append($o-selected-color-palettes-names, 'empresarial');

$o-website-values-palettes: (
    (
        'color-palettes-name': 'empresarial',
        'font': 'SYSTEM_FONTS',

        'btn-padding-y': 0.5rem,
        'btn-padding-x': 1rem,
        'btn-border-radius': 0.5rem,
        'btn-border-radius-sm': 0.25rem,
        'btn-border-radius-lg': 0.75rem,
        'input-border-radius': 0.5rem,
        'input-border-radius-sm': 0.25rem,
        'input-border-radius-lg': 0.75rem,

        'link-underline': 'hover',
        'header-links-style': 'default',
    ),
);
```

`menu`, `footer` y `copyright` son números de combinación (`o_cc1`…`o_cc5`). El pie por
defecto de Odoo es `o_cc5` en 17–18 y `o_cc2` en 19; el preset lo fija en `o_cc2` para que
las tres series se vean igual.

Reglas para cambiar la paleta:

- Los enlaces no salen exactamente en o-color-1. Odoo los oscurece (`auto-contrast`) en
  pasos de 1 % de luminosidad, hasta 25, mientras la suma de diferencias RGB con el fondo
  no llegue a 500. Ese umbral no es WCAG. Con `#0067CE` el enlace se pinta en `#0058AF`
  (comprobado en Odoo 19), con 7:1 sobre blanco, y en `#004D9B` sobre o-color-3; los
  botones conservan `#0067CE`.
- o-color-1 y o-color-5 deben separarse al menos 3:1: en `o_cc4` el botón primario usa
  o-color-5 sobre fondo o-color-1. `#0067CE` frente a `#14171C` da 3,3:1.
- o-color-5 sobre o-color-3 lleva los títulos de `o_cc2`: mantener 4,5:1.
- Para una marca monocroma (acento casi negro), cambia o-color-5 por un gris oscuro
  distinto o evita `o_cc4` con botones: si no, el botón se funde.

`scripts/audit_website.py` comprueba estas relaciones en cada paleta que encuentre y
simula el ajuste de enlaces de Odoo antes de medir el contraste WCAG.

## Fuentes

`SYSTEM_FONTS` existe en las tres series, es la primera configuración de fuentes y no
descarga nada. Para una fuente de marca publicada en Google Fonts, decláralo como hace
`theme_test_custo` (cambia `Mi Fuente` por su nombre); sin conversión local se pedirá a
Google Fonts:

```scss
$o-theme-font-configs: map-merge($o-theme-font-configs, (
    'Mi Fuente': (
        'family': ('Mi Fuente', sans-serif),
        'url': 'Mi+Fuente:400,500,600',
    ),
));
```

Y en la paleta: `'font': 'Mi Fuente'`. Si la política de privacidad no permite llamadas a
Google, usa `SYSTEM_FONTS` o sube la fuente desde el editor (18+ guarda
`uploaded-local-fonts`).

## `bootstrap_overridden.scss`

Se antepone a `web._assets_frontend_helpers` para que sus `!default` ganen a los de
`website`. Solo variables presentes en Bootstrap 5.1.3 (Odoo 17) y 5.3.3 (18–19):

```scss
$border-radius: 0.5rem !default;
$border-radius-sm: 0.25rem !default;
$border-radius-lg: 0.75rem !default;
$card-border-radius: 0.75rem !default;
$card-border-color: rgba(20, 23, 28, 0.1) !default;
$card-cap-bg: transparent !default;
$alert-border-radius: 0.5rem !default;
$badge-border-radius: 50rem !default;
$badge-font-weight: 500 !default;
$btn-font-weight: 500 !default;
$headings-font-weight: 600 !default;
$table-th-font-weight: 600 !default;
$input-btn-focus-width: 0.125rem !default;
$box-shadow-sm: 0 1px 2px rgba(20, 23, 28, 0.06), 0 4px 12px rgba(20, 23, 28, 0.08) !default;
```

## `website.scss`

Acotado a `#wrapwrap` (contenedor de `web.frontend_layout` en 17–19) para no tocar el
backend. `--o-color-N` son las variables CSS que Odoo publica para la paleta activa.

```scss
#wrapwrap {
    --brand-focus: var(--o-color-5);

    .o_cc4, .o_cc5 {
        --brand-focus: var(--o-color-4);
    }

    a:focus-visible,
    button:focus-visible,
    .btn:focus-visible,
    input:focus-visible,
    select:focus-visible,
    textarea:focus-visible,
    [tabindex]:focus-visible {
        outline: 2px solid var(--brand-focus);
        outline-offset: 2px;
        box-shadow: none;
    }

    .table > thead th {
        color: $text-muted;
        text-transform: none;
    }
}

@media (prefers-reduced-motion: reduce) {
    #wrapwrap *,
    #wrapwrap *::before,
    #wrapwrap *::after {
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
        scroll-behavior: auto !important;
    }
}
```

## Backend con la misma marca (opcional)

Las variables del cliente web (`$o-brand-primary`, `$o-action`, `$o-success`…) son
`!default` en `web/static/src/scss/primary_variables.scss` (17–19). En 19, `web_enterprise`
antepone las suyas con `('before', 'web/static/src/scss/primary_variables.scss', …)` y fija
`$o-action` aparte de la marca. Para que tu marca gane
en Community y Enterprise, antepón el archivo al bundle y usa solo valores literales (se
evalúa antes de las funciones de Odoo):

```python
'web._assets_primary_variables': [
    ('prepend', 'website_brand_empresarial/static/src/scss/backend_brand.scss'),
],
```

```scss
$o-brand-primary: #0067CE !default;
$o-action: #0067CE !default;
```

Cambia solo marca y acción. No reescribas el cliente web: Odoo ya cuida densidad,
foco y estados.

## Comprobar

Este preset se instaló y renderizó en Odoo 19 (`19.0+e`): el SCSS compila, la paleta
`empresarial` queda activa y el foco se ve en fondos claros y oscuros. En 17 y 18
no se ha renderizado.

1. Actualizar el módulo y recargar el sitio con `?debug=assets` para ver errores SCSS.
2. Abrir el editor web: la paleta `empresarial` debe aparecer y poder cambiarse.
3. Recorrer la página con Tab: el foco debe verse en fondos claros y en `o_cc4`/`o_cc5`.
4. Ejecutar `python3 scripts/audit_website.py RUTA_DEL_ADDON`.
