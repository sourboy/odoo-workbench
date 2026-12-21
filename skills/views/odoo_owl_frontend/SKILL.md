---
name: odoo-owl-frontend
description: Componentes OWL según versión y servicios nativos, evitando APIs inventadas y cargas masivas en navegador.
---

# OWL por serie

Contrasta imports y plantilla del grafo con los assets de la serie real. Prueba carga lenta,
segunda petición que termina antes de la primera y salida de la vista durante la espera. Verifica
que solo se muestra el resultado vigente, que el error permite recuperarse y que la acción nativa
sigue funcionando.

Código upstream consultado: Odoo 15 incluye OWL 1.4.11; 16–19 incluyen OWL 2 en las
ramas revisadas. No portar ejemplos OWL 2 a 15 ni deducir OWL 3 para 19.
Preferir vistas/acciones estándar; componente propio solo para interacción necesaria.
Para la reactividad por señales de Owl 3 y sus diferencias con Owl 2, ver
[Owl 3 (signals)](references/owl-3-signals.md).

## Componente mínimo OWL 2

<!-- odoo-example: {"versions": [16, 17, 18, 19], "level": "source-reviewed", "requires": "Componente hijo, no acción registrada automáticamente; añadir JS/XML a assets backend."} -->
```javascript
/** @odoo-module **/
import { Component, useState } from "@odoo/owl";

export class AnalyticsCounter extends Component {
    setup() {
        this.state = useState({ count: 0 });
    }
    increment() {
        this.state.count += 1;
    }
}
AnalyticsCounter.template = "analytics_demo.Counter";
```

<!-- odoo-example: {"versions": [16, 17, 18, 19], "level": "source-reviewed", "requires": "Montar AnalyticsCounter desde componente padre en webclient de la serie."} -->
```xml
<templates xml:space="preserve">
    <t t-name="analytics_demo.Counter" owl="1">
        <button type="button" t-on-click="increment">
            <t t-esc="state.count"/>
        </button>
    </t>
</templates>
```

Mutar estado de useState es válido. No usar shouldUpdate como supuesto hook OWL 2.
Servicios ORM/action/notification se obtienen en setup; comprobar rutas de imports
y RPC en serie exacta (rpc service y función rpc no son intercambiables).
Promise.all ejecuta varias llamadas concurrentes, NO las convierte en un RPC.

useBus gestiona ciclo de vida sobre bus compartido; crear un bus nuevo en cada
componente no los comunica. Limpiar timers/listeners; evitar respuesta antigua
sobrescribiendo búsqueda nueva. t-key estable, límites/paginación backend y permisos
ORM. No implementar virtual scrolling por un umbral arbitrario. Probar montaje,
destrucción, errores RPC, carreras de respuestas y asset bundle real.

## OWL 3: aún sin serie estable

Bundles revisados el 2026-12-19: `19.0` y `saas-19.1`–`saas-19.3` traen OWL 2.8.4;
`saas-19.4` trae `3.0.0-saas-19.4`; `master` trae `3.0.0-beta.2`. No asumir que la
futura 20.0 conserve esta API hasta que exista la rama; leer `__info__.version` del
`owl.js` de la instancia antes de elegir sintaxis.

API exportada en `master`: `signal(valor)` se lee llamándolo (`s()`) y se escribe con
`s.set(valor)`; `computed(fn)` deriva valores de solo lectura; `effect(fn)` reacciona a
cambios; `proxy()` cubre objetos reactivos. `useState` ya no se exporta: un componente
OWL 2 que lo use deja de funcionar en esa rama. Migrar componente por componente,
volver a probar carreras de RPC y destrucción, y no mezclar ejemplos OWL 2 y OWL 3 en
un mismo addon. Sin ejemplo certificado aquí: ninguna serie estable usa OWL 3 todavía.
