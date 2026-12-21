# Owl 3 (signals) frente a Owl 2

Owl 3 es una versión mayor de `@odoo/owl` con reactividad explícita por señales. Las ramas
16–19 de Odoo incluyen Owl 2, así que **no portes código Owl 3 a esas series** ni asumas
que una serie concreta lo trae: confirma `addons/web/static/lib/owl/owl.js` de la rama real.

| Aspecto | Owl 2 (16–19) | Owl 3 |
| --- | --- | --- |
| Estado | `useState(...)` con proxy | `signal(valor)`; se lee `this.x()` y se escribe `this.x.set(v)` |
| Derivados | getters o `onWillRender` | `computed(() => ...)` |
| Efectos | `useEffect`, `onMounted` | `effect(() => ...)` |
| Formularios | `t-model` sobre propiedad | `t-model` sobre una señal |
| Props cambiantes | `onWillUpdateProps` | señales como props |

Ejemplo de referencia (solo para entornos con Owl 3, no para 16–19):

```javascript
import { Component, signal, computed, xml } from "@odoo/owl";

class Counter extends Component {
    static template = xml`<button t-on-click="this.increment"><t t-out="this.double()"/></button>`;
    count = signal(0);
    double = computed(() => this.count() * 2);
    increment() { this.count.set(this.count() + 1); }
}
```

## Uso en odoo-dev

`odoo-dev panel` no usa el build oficial de Owl: incluye un runtime propio y pequeño
(`panel_files/owl3_runtime.js`) con la misma API de señales y un subconjunto de QWeb. Se
eligió así porque el compilador de plantillas oficial necesita `new Function`, que obliga a
`'unsafe-eval'` en la política CSP. El panel es de solo lectura y funciona sin red.

Al migrar un componente de Owl 2 a Owl 3, sustituye `useState` por señales, mueve cálculos
de `onWillRender` a `computed` y prueba montaje, destrucción y carreras de respuesta con el
bundle real de la serie.
