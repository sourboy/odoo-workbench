/* Owl 3 Read-Only Visual Architecture, DevOps, Security & Tests Panel for Odoo Workbench */
(function (global) {
  "use strict";

  const { Component, signal, computed, xml, mount } = global.owl3;

  class PanelApp extends Component {
    static template = xml`
      <div>
        <header class="topbar">
          <div class="brand">
            <h1>Odoo Workbench · Centro Visual</h1>
            <span class="badge" t-out="'Odoo ' + this.data().series"/>
            <span class="badge" t-out="this.data().environment.kind_label"/>
            <span class="badge info">Solo lectura</span>
          </div>
          <div class="top-actions">
            <button class="btn" type="button" t-on-click="this.toggleView"
                    t-out="this.executive() ? 'Vista técnica' : 'Resumen ejecutivo'"/>
            <span class="status-note" t-out="this.statusNote()"/>
            <button t-if="this.data().live_api" class="btn" type="button" t-on-click="this.refreshLive">
              Refrescar lectura
            </button>
          </div>
        </header>

        <main t-if="this.executive()" class="container">
          <section class="card">
            <div class="kpi-label" t-out="this.data().environment.root_label"/>
            <h2>Entrega pendiente de verificación</h2>
            <p t-out="'Módulos revisados: ' + this.data().tests_and_i18n.addon_count"/>
            <p t-out="'Observaciones de seguridad y estilo: ' + this.data().security_and_style.total"/>
            <p t-out="'Módulos con importación de pruebas detectada: ' + this.data().tests_and_i18n.with_tests"/>
            <p class="notice warning">No se ejecutaron pruebas ni se comparó con la versión anterior.</p>
            <p t-if="this.data().tests_and_i18n.addon_count === 0">Comprueba la carpeta seleccionada antes de evaluar los resultados.</p>
            <h3>Próximo paso</h3>
            <p>Solicita al equipo que revise los avisos, compare los cambios y confirme las pruebas en Odoo.</p>
          </section>
        </main>
        <nav t-if="!this.executive()" class="tabs" role="tablist" aria-label="Secciones del panel">
          <button type="button" role="tab" t-att-class="this.tabClass('env')"
                  t-att-aria-selected="this.tabSelected('env')" t-on-click="this.setTab('env')">
            Mapa del ambiente
          </button>
          <button type="button" role="tab" t-att-class="this.tabClass('devops')"
                  t-att-aria-selected="this.tabSelected('devops')" t-on-click="this.setTab('devops')">
            DevOps y grafo
          </button>
          <button type="button" role="tab" t-att-class="this.tabClass('security')"
                  t-att-aria-selected="this.tabSelected('security')" t-on-click="this.setTab('security')">
            Seguridad y OCA
            <span class="badge" t-out="this.data().security_and_style.total"/>
          </button>
          <button type="button" role="tab" t-att-class="this.tabClass('tests')"
                  t-att-aria-selected="this.tabSelected('tests')" t-on-click="this.setTab('tests')">
            Tests e i18n
            <span class="badge" t-out="this.data().tests_and_i18n.addon_count"/>
          </button>
          <button type="button" role="tab" t-att-class="this.tabClass('gate')"
                  t-att-aria-selected="this.tabSelected('gate')" t-on-click="this.setTab('gate')">
            Entrega y riesgo
          </button>
        </nav>

        <main t-if="!this.executive()" class="container">
          <p class="muted">Archivos actuales · Sin comparación anterior · Pruebas sin ejecutar. Para comparar, usa analyze con --before.</p>
          <div class="kpis">
            <div class="card">
              <div class="kpi-label">Organización</div>
              <div class="kpi-value" t-out="this.data().environment.short_kind"/>
              <div class="kpi-sub" t-out="this.data().environment.mode_label"/>
            </div>
            <div class="card">
              <div class="kpi-label">Seguridad (Strix) y Validación</div>
              <div class="kpi-value" t-out="this.data().security_and_style.security_errors + ' err · ' + this.data().security_and_style.security_warnings + ' avisos'"/>
              <div class="kpi-sub" t-out="'Estilo OCA: ' + this.data().security_and_style.style_total + ' observaciones'"/>
            </div>
            <div class="card">
              <div class="kpi-label">Tests Estáticos Detectados</div>
              <div class="kpi-value" t-out="this.data().tests_and_i18n.with_tests + ' / ' + this.data().tests_and_i18n.addon_count + ' módulos'"/>
              <div class="kpi-sub" t-out="this.data().tests_and_i18n.total_test_methods + ' métodos test_* · ejecución: ' + this.data().runtime_validation"/>
            </div>
            <div class="card">
              <div class="kpi-label">Riesgo y Entrega</div>
              <div class="kpi-value" t-out="this.data().delivery.risk_label"/>
              <div class="kpi-sub" t-out="'Estado release: ' + this.data().delivery.release_status"/>
            </div>
          </div>

          <!-- TAB 1: AMBIENTE -->
          <section t-if="this.activeTab() === 'env'">
            <div class="notice">
              Vista estrictamente de <b>solo lectura</b>: refleja cómo están repartidas tus carpetas, rutas de carga y documentos para IA sin tocar bases de datos, secretos ni contenedores.
            </div>
            <div class="grid-2">
              <div class="card">
                <h2>Distribución de carpetas del ambiente</h2>
                <div class="muted spaced" t-out="'Raíz inspeccionada: ' + this.data().environment.root_label"/>
                <div class="list-row" t-foreach="this.data().environment.folders" t-as="folder" t-key="folder.path">
                  <div>
                    <b class="mono" t-out="folder.path"/>
                    <div class="muted" t-out="folder.purpose"/>
                  </div>
                  <span t-att-class="folder.editable ? 'badge editable' : 'badge ro'"
                        t-out="folder.access_label"/>
                </div>
              </div>

              <div class="card">
                <h2>Documentación para Humanos y Agentes IA</h2>
                <div class="list-row" t-foreach="this.data().environment.ai_docs" t-as="doc" t-key="doc.file">
                  <div>
                    <b class="mono" t-out="doc.file"/>
                    <div class="muted" t-out="doc.role"/>
                  </div>
                  <span t-att-class="doc.present ? 'badge ok' : 'badge warn'"
                        t-out="doc.present ? 'Presente' : 'Pendiente'"/>
                </div>

                <h2 class="section-gap">Orden activo de carga (addons_path)</h2>
                <div t-if="this.data().environment.addons_path.length === 0" class="muted">
                  Sin workspace activo en esta ruta; inspeccionando carpeta de módulos directamente.
                </div>
                <div class="list-row" t-foreach="this.data().environment.addons_path" t-as="ap" t-key="ap.order">
                  <div>
                    <b t-out="ap.order + '. '"/>
                    <span class="mono" t-out="ap.label"/>
                  </div>
                  <span t-att-class="ap.editable ? 'badge editable' : 'badge'" t-out="ap.role"/>
                </div>
              </div>
            </div>

            <div class="card" t-if="this.data().environment.hub_projects.length > 0">
              <h2>Proyectos registrados en tu Ambiente Completo (Hub)</h2>
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Proyecto</th>
                      <th>Serie</th>
                      <th>Modo</th>
                      <th>Base de datos</th>
                      <th>URL HTTP local</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr t-foreach="this.data().environment.hub_projects" t-as="proj" t-key="proj.name">
                      <td><b t-out="proj.name"/></td>
                      <td><span class="badge teal" t-out="proj.series"/></td>
                      <td class="mono" t-out="proj.mode"/>
                      <td class="mono" t-out="proj.database"/>
                      <td class="mono" t-out="'http://127.0.0.1:' + proj.port + '/web/login'"/>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          <!-- TAB 2: DEVOPS & GRAPH -->
          <section t-if="this.activeTab() === 'devops'">
            <div class="card">
              <h2>Topología DevOps: local → CI</h2>
              <p class="muted spaced">Aislamiento de contenedores, secretos fuera de Git, montajes de solo lectura y compuertas de entrega.</p>
              <svg class="svg-box" viewBox="0 0 980 230" role="img" aria-label="Diagrama DevOps Odoo Workbench">
                <line t-foreach="this.data().devops.edges" t-as="edge" t-key="edge.id" class="dn-edge"
                      t-att-x1="edge.x1" t-att-y1="edge.y1" t-att-x2="edge.x2" t-att-y2="edge.y2"/>
                <g t-foreach="this.data().devops.nodes" t-as="dn" t-key="dn.id">
                  <rect t-att-x="dn.x" t-att-y="dn.y" width="172" height="72" rx="10"
                        t-att-class="dn.ok ? 'dn-box ok' : 'dn-box'"/>
                  <text t-att-x="dn.x + 86" t-att-y="dn.y + 26" text-anchor="middle" class="dn-title" t-out="dn.title"/>
                  <text t-att-x="dn.x + 86" t-att-y="dn.y + 45" text-anchor="middle" class="dn-sub" t-out="dn.subtitle"/>
                  <text t-att-x="dn.x + 86" t-att-y="dn.y + 61" text-anchor="middle"
                        t-att-class="dn.ok ? 'dn-badge ok' : 'dn-badge'" t-out="dn.badge"/>
                </g>
              </svg>
              <div class="list-row" t-foreach="this.data().devops.controls" t-as="ctrl" t-key="ctrl.name">
                <div>
                  <b t-out="ctrl.name"/>
                  <div class="muted" t-out="ctrl.detail"/>
                </div>
                <span t-att-class="ctrl.status === 'ok' ? 'badge ok' : (ctrl.status === 'warn' ? 'badge warn' : 'badge')"
                      t-out="ctrl.label"/>
              </div>
            </div>

            <div class="card">
              <h2>Grafo Interactivo de Módulos, Modelos, Campos y Vistas</h2>
              <div class="toolbar">
                <input id="graph-search" class="input" type="text"
                       placeholder="Filtrar nodo (ej. res.partner, sale, campo, método)…"
                       t-model="this.graphQuery"/>
                <select id="graph-kind" class="select" t-model="this.graphKind">
                  <option value="">Todos los tipos</option>
                  <option value="addon">Módulos</option>
                  <option value="model">Modelos</option>
                  <option value="field">Campos</option>
                  <option value="method">Métodos</option>
                  <option value="xml">Vistas / XML</option>
                </select>
              </div>
              <div class="muted" t-out="this.filteredGraphNodes().length + ' nodos coinciden · haz clic para inspeccionar relaciones'"/>
              <div class="match-pills">
                <button type="button"
                        t-foreach="this.visibleGraphPills()" t-as="gn" t-key="gn.id"
                        t-att-class="this.isSelectedNode(gn.id) ? 'chip active' : 'chip'"
                        t-on-click="this.selectGraphNode(gn.id)"
                        t-out="gn.label"/>
              </div>

              <div t-if="this.currentGraphNode()">
                <svg class="svg-box" t-att-viewBox="'0 0 820 ' + this.graphDiagram().height">
                  <line t-foreach="this.graphDiagram().lines" t-as="ln" t-key="ln.key" class="gn-line"
                        t-att-x1="ln.x1" t-att-y1="ln.y1" t-att-x2="ln.x2" t-att-y2="ln.y2"/>
                  <g t-foreach="this.graphDiagram().boxes" t-as="bx" t-key="bx.id"
                     t-att-class="bx.center ? 'node-btn center' : 'node-btn'" t-on-click="this.selectGraphNode(bx.id)">
                    <rect t-att-x="bx.x - 115" t-att-y="bx.y - 24" width="230" height="48" rx="10" class="gn-box"/>
                    <text t-att-x="bx.x" t-att-y="bx.y - 5" text-anchor="middle" class="gn-kind" t-out="bx.kind"/>
                    <text t-att-x="bx.x" t-att-y="bx.y + 13" text-anchor="middle" class="gn-label" t-out="bx.shortLabel"/>
                  </g>
                </svg>
                <p class="muted"
                   t-out="'Nodo seleccionado: ' + this.currentGraphNode().id + ' · Consumidores a la izquierda, dependencias a la derecha.'"/>
              </div>
              <div t-else="" class="muted">No se encontraron nodos en el grafo para el filtro actual.</div>
            </div>
          </section>

          <!-- TAB 3: SECURITY & OCA -->
          <section t-if="this.activeTab() === 'security'">
            <div class="card">
              <h2>Auditoría de Seguridad (Lógica Strix), Validación y Estilo OCA</h2>
              <div class="toolbar">
                <input id="sec-search" class="input" type="text"
                       placeholder="Buscar por regla, módulo, archivo o mensaje…"
                       t-model="this.findingQuery"/>
                <button type="button" t-att-class="this.severityFilter() === 'all' ? 'chip active' : 'chip'"
                        t-on-click="this.setSeverity('all')">Todos</button>
                <button type="button" t-att-class="this.severityFilter() === 'error' ? 'chip active' : 'chip'"
                        t-on-click="this.setSeverity('error')">Errores</button>
                <button type="button" t-att-class="this.severityFilter() === 'warning' ? 'chip active' : 'chip'"
                        t-on-click="this.setSeverity('warning')">Avisos</button>
                <select id="sec-source" class="select" t-model="this.sourceFilter">
                  <option value="all">Todas las fuentes</option>
                  <option value="security">Seguridad (Strix)</option>
                  <option value="validation">Validación de Addon</option>
                  <option value="style">Calidad OCA (style)</option>
                </select>
              </div>

              <div t-if="this.filteredFindings().length === 0" class="notice">
                Sin hallazgos para el filtro seleccionado. Recuerda complementar el análisis estático con pruebas reales en contenedor.
              </div>
              <div t-else="" class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Severidad</th>
                      <th>Origen</th>
                      <th>Regla</th>
                      <th>Ubicación</th>
                      <th>Detalle</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr t-foreach="this.filteredFindings()" t-as="f" t-key="f.key">
                      <td><span t-att-class="'badge ' + f.severity" t-out="f.severity === 'error' ? 'Error' : 'Aviso'"/></td>
                      <td><span class="badge ro" t-out="f.source_label"/></td>
                      <td class="mono" t-out="f.rule"/>
                      <td class="mono" t-out="f.location"/>
                      <td t-out="f.message"/>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          <!-- TAB 4: TESTS & I18N -->
          <section t-if="this.activeTab() === 'tests'">
            <div class="notice warning">
              <b>Transparencia de pruebas:</b> este panel inspecciona el código en solo lectura sin ejecutar Odoo. Los conteos muestran <b>tests detectados estáticamente</b>; la validación en tiempo de ejecución permanece en <code class="mono" t-out="this.data().runtime_validation"/> hasta correr <code class="mono">./odoo-local test &lt;modulo&gt;</code> o CI.
            </div>
            <div class="card">
              <h2>Reporte de Pruebas y Traducciones (.po) por Módulo</h2>
              <div t-if="this.data().tests_and_i18n.modules.length === 0" class="muted">
                Todavía no hay módulos propios en <code class="mono">addons/custom/</code>. Crea el primero con <code class="mono">odoo-dev scaffold</code>.
              </div>
              <div t-else="" class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Módulo</th>
                      <th>Versión</th>
                      <th>Archivos test_*</th>
                      <th>Clases Test</th>
                      <th>Métodos test_*</th>
                      <th>Cobertura i18n (.po)</th>
                      <th>Estado</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr t-foreach="this.data().tests_and_i18n.modules" t-as="m" t-key="m.name">
                      <td><b class="mono" t-out="m.name"/></td>
                      <td class="mono" t-out="m.version"/>
                      <td t-out="m.test_files"/>
                      <td t-out="m.test_classes"/>
                      <td><b t-out="m.test_methods"/></td>
                      <td>
                        <div class="progress"><span t-att-style="'width:' + m.i18n_pct + '%'"/></div>
                        <span class="mono" t-out="m.i18n_label"/>
                      </td>
                      <td>
                        <span t-att-class="m.discovery === 'imported' ? 'badge info' : 'badge warn'"
                              t-out="m.discovery_label"/>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </section>

          <!-- TAB 5: DELIVERY GATE -->
          <section t-if="this.activeTab() === 'gate'">
            <div class="grid-2">
              <div class="card">
                <h2>Evaluación de Riesgo del Cambio</h2>
                <p>
                  Nivel actual:
                  <span t-att-class="'badge ' + this.data().delivery.risk" t-out="this.data().delivery.risk_label"/>
                </p>
                <div t-if="this.data().delivery.factors.length === 0" class="muted">
                  No se detectaron factores de riesgo estructurales elevados en los módulos inspeccionados.
                </div>
                <div class="list-row" t-foreach="this.data().delivery.factors" t-as="fac" t-key="fac">
                  <span t-out="fac"/>
                </div>
              </div>

              <div class="card">
                <h2>Requisitos de la Compuerta de Entrega (Gate)</h2>
                <div class="list-row" t-foreach="this.data().delivery.checklist" t-as="chk" t-key="chk.id">
                  <div>
                    <b t-out="chk.title"/>
                    <div class="muted" t-out="chk.detail"/>
                  </div>
                  <span t-att-class="chk.ok ? 'badge ok' : 'badge warn'"
                        t-out="chk.ok ? 'Verificado' : 'Pendiente'"/>
                </div>
              </div>
            </div>
          </section>
        </main>
      </div>
    `;

    toggleView() {
      this.executive.set(!this.executive());
    }

    setup() {
      this.executive = signal(global.location.hash === "#resumen");
      this.data = signal(this.props.initialData);
      this.activeTab = signal("env");
      this.statusNote = signal("Instantánea local cargada");
      this.findingQuery = signal("");
      this.severityFilter = signal("all");
      this.sourceFilter = signal("all");
      this.graphQuery = signal("");
      this.graphKind = signal("");
      const firstNode = (this.props.initialData.graph.nodes[0] || {}).id || "";
      this.selectedNodeId = signal(firstNode);

      this.filteredFindings = computed(() => {
        const q = this.findingQuery().trim().toLowerCase();
        const sev = this.severityFilter();
        const src = this.sourceFilter();
        return (this.data().security_and_style.findings || []).filter((f) => {
          if (sev !== "all" && f.severity !== sev) return false;
          if (src !== "all" && f.source !== src) return false;
          if (!q) return true;
          return (
            f.rule.toLowerCase().includes(q) ||
            f.location.toLowerCase().includes(q) ||
            f.message.toLowerCase().includes(q)
          );
        });
      });

      this.filteredGraphNodes = computed(() => {
        const q = this.graphQuery().trim().toLowerCase();
        const kind = this.graphKind();
        return (this.data().graph.nodes || []).filter((n) => {
          if (kind && n.kind !== kind) return false;
          if (!q) return true;
          return n.id.toLowerCase().includes(q) || n.label.toLowerCase().includes(q);
        });
      });

      this.visibleGraphPills = computed(() => this.filteredGraphNodes().slice(0, 22));

      this.currentGraphNode = computed(() => {
        const nodes = this.data().graph.nodes || [];
        const sel = this.selectedNodeId();
        return nodes.find((n) => n.id === sel) || this.filteredGraphNodes()[0] || nodes[0] || null;
      });

      this.graphDiagram = computed(() => {
        const center = this.currentGraphNode();
        if (!center) return { height: 140, boxes: [], lines: [] };
        const nodes = this.data().graph.nodes || [];
        const byId = new Map(nodes.map((n) => [n.id, n]));
        const links = this.data().graph.links || [];
        const left = [];
        const right = [];
        for (const e of links) {
          if (e.target === center.id && byId.has(e.source) && left.length < 5 && !left.includes(e.source)) {
            left.push(e.source);
          } else if (e.source === center.id && byId.has(e.target) && right.length < 5 && !right.includes(e.target)) {
            right.push(e.target);
          }
        }
        const rows = Math.max(2, left.length, right.length);
        const height = rows * 62 + 24;
        const cy = Math.round(height / 2);
        const short = (s) => (s.length > 26 ? "…" + s.slice(-25) : s);
        const boxes = [{ id: center.id, kind: center.kind, shortLabel: short(center.label), x: 410, y: cy, center: true }];
        const lines = [];
        left.forEach((id, idx) => {
          const n = byId.get(id);
          const y = Math.round(cy + (idx - (left.length - 1) / 2) * 60);
          boxes.push({ id: n.id, kind: n.kind, shortLabel: short(n.label), x: 135, y, center: false });
          lines.push({ key: "L-" + id, x1: 250, y1: y, x2: 295, y2: cy });
        });
        right.forEach((id, idx) => {
          const n = byId.get(id);
          const y = Math.round(cy + (idx - (right.length - 1) / 2) * 60);
          boxes.push({ id: n.id, kind: n.kind, shortLabel: short(n.label), x: 685, y, center: false });
          lines.push({ key: "R-" + id, x1: 525, y1: cy, x2: 570, y2: y });
        });
        return { height, boxes, lines };
      });
    }

    setTab(tab) {
      return () => this.activeTab.set(tab);
    }

    tabClass(tab) {
      return this.activeTab() === tab ? "tab active" : "tab";
    }

    tabSelected(tab) {
      return this.activeTab() === tab ? "true" : "false";
    }

    setSeverity(sev) {
      return () => this.severityFilter.set(sev);
    }

    selectGraphNode(id) {
      return () => this.selectedNodeId.set(id);
    }

    isSelectedNode(id) {
      const node = this.currentGraphNode();
      return Boolean(node) && node.id === id;
    }

    async refreshLive() {
      if (!global.fetch) return;
      this.statusNote.set("Actualizando lectura…");
      try {
        const resp = await global.fetch("/api/snapshot", { method: "GET", headers: { Accept: "application/json" } });
        if (!resp.ok) throw new Error("HTTP " + resp.status);
        const next = await resp.json();
        this.data.set(next);
        this.statusNote.set("Actualizado a las " + new Date().toLocaleTimeString());
      } catch (_) {
        this.statusNote.set("No se pudo refrescar (servidor detenido)");
      }
    }
  }

  function bootPanel() {
    const el = document.getElementById("odoo-dev-panel-data");
    const target = document.getElementById("app");
    if (!el || !target) return null;
    const initialData = JSON.parse(el.textContent);
    return mount(PanelApp, target, { props: { initialData } });
  }

  global.OdooDevPanel = { PanelApp, bootPanel };
  if (typeof document !== "undefined" && document.getElementById("app")) {
    bootPanel();
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
