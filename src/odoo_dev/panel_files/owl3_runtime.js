/* In-house mini runtime for the Odoo Dev panel, modelled on the Owl 3 signal API.
 * NOT the official @odoo/owl build: Owl compiles templates with `new Function`, which needs
 * CSP 'unsafe-eval'. This runtime interprets a QWeb subset (t-if/t-elif/t-else, t-foreach/t-as,
 * t-out, t-att-*, t-on-*, t-model) with a safe expression parser: zero eval, zero new Function.
 * Exposes signal(), computed(), effect(), xml``, Component and mount() on globalThis.owl3.
 * Templates are parsed as XML: write `&amp;&amp;` (or a component method) instead of `&&`.
 */
(function (global) {
  "use strict";

  let activeEffect = null;

  function cleanupEffect(runner) {
    for (const dep of runner.deps) {
      dep.delete(runner);
    }
    runner.deps.clear();
  }

  function signal(initialValue) {
    let value = initialValue;
    const subscribers = new Set();
    function read() {
      if (activeEffect) {
        subscribers.add(activeEffect);
        activeEffect.deps.add(subscribers);
      }
      return value;
    }
    read._isSignal = true;
    read.peek = function () {
      return value;
    };
    read.set = function (nextValue) {
      if (Object.is(value, nextValue)) return;
      value = nextValue;
      for (const sub of Array.from(subscribers)) {
        sub();
      }
    };
    read.update = function (updater) {
      read.set(updater(value));
    };
    return read;
  }

  function effect(fn) {
    let cleanup = null;
    let disposed = false;
    const runner = function () {
      if (disposed) return;
      if (typeof cleanup === "function") {
        try { cleanup(); } catch (_) {}
        cleanup = null;
      }
      cleanupEffect(runner);
      const prev = activeEffect;
      activeEffect = runner;
      try {
        cleanup = fn() || null;
      } finally {
        activeEffect = prev;
      }
    };
    runner.deps = new Set();
    runner();
    return function dispose() {
      disposed = true;
      if (typeof cleanup === "function") {
        try { cleanup(); } catch (_) {}
        cleanup = null;
      }
      cleanupEffect(runner);
    };
  }

  function computed(computeFn) {
    const inner = signal(undefined);
    let initialized = false;
    const stop = effect(function () {
      const next = computeFn();
      if (!initialized) {
        initialized = true;
        inner.set(next);
      } else {
        inner.set(next);
      }
    });
    function read() {
      return inner();
    }
    read._isSignal = true;
    read.peek = function () {
      return inner.peek();
    };
    read.dispose = stop;
    return read;
  }

  /* Safe recursive-descent expression parser (supports Owl 3 expressions without eval/Function). */
  function tokenize(expr) {
    const tokens = [];
    let i = 0;
    const n = expr.length;
    while (i < n) {
      const ch = expr[i];
      if (/\s/.test(ch)) { i++; continue; }
      const three = expr.slice(i, i + 3);
      if (three === "===" || three === "!==") {
        tokens.push({ t: "op", v: three }); i += 3; continue;
      }
      const two = expr.slice(i, i + 2);
      if (["==", "!=", "<=", ">=", "&&", "||"].includes(two)) {
        tokens.push({ t: "op", v: two }); i += 2; continue;
      }
      if ("+-*/%<>!".includes(ch)) {
        tokens.push({ t: "op", v: ch }); i++; continue;
      }
      if ("()[].,?:".includes(ch)) {
        tokens.push({ t: ch, v: ch }); i++; continue;
      }
      if (ch === "'" || ch === '"') {
        const quote = ch;
        i++;
        let s = "";
        while (i < n && expr[i] !== quote) {
          if (expr[i] === "\\" && i + 1 < n) { i++; s += expr[i]; }
          else { s += expr[i]; }
          i++;
        }
        i++;
        tokens.push({ t: "str", v: s });
        continue;
      }
      if (/[0-9]/.test(ch)) {
        let num = "";
        while (i < n && /[0-9.]/.test(expr[i])) { num += expr[i++]; }
        tokens.push({ t: "num", v: Number(num) });
        continue;
      }
      if (/[a-zA-Z_$]/.test(ch)) {
        let id = "";
        while (i < n && /[a-zA-Z0-9_$]/.test(expr[i])) { id += expr[i++]; }
        tokens.push({ t: "id", v: id });
        continue;
      }
      throw new Error("Unexpected token in expression: " + expr);
    }
    return tokens;
  }

  const AST_CACHE = new Map();

  function parseExpr(expr) {
    const key = expr.trim();
    if (!key) return { k: "lit", v: undefined };
    if (AST_CACHE.has(key)) return AST_CACHE.get(key);
    const tokens = tokenize(key);
    let pos = 0;
    const peek = () => tokens[pos];
    const consume = (expected) => {
      const tok = tokens[pos++];
      if (expected && (!tok || tok.t !== expected)) {
        throw new Error("Expected " + expected + " in: " + expr);
      }
      return tok;
    };

    function parseTernary() {
      let node = parseOr();
      if (peek() && peek().t === "?") {
        consume("?");
        const consequent = parseTernary();
        consume(":");
        const alternate = parseTernary();
        return { k: "cond", test: node, cons: consequent, alt: alternate };
      }
      return node;
    }

    function parseOr() {
      let left = parseAnd();
      while (peek() && peek().t === "op" && peek().v === "||") {
        consume();
        left = { k: "bin", op: "||", l: left, r: parseAnd() };
      }
      return left;
    }

    function parseAnd() {
      let left = parseEq();
      while (peek() && peek().t === "op" && peek().v === "&&") {
        consume();
        left = { k: "bin", op: "&&", l: left, r: parseEq() };
      }
      return left;
    }

    function parseEq() {
      let left = parseRel();
      while (peek() && peek().t === "op" && ["===", "!==", "==", "!="].includes(peek().v)) {
        const op = consume().v;
        left = { k: "bin", op, l: left, r: parseRel() };
      }
      return left;
    }

    function parseRel() {
      let left = parseAdd();
      while (peek() && peek().t === "op" && ["<", ">", "<=", ">="].includes(peek().v)) {
        const op = consume().v;
        left = { k: "bin", op, l: left, r: parseAdd() };
      }
      return left;
    }

    function parseAdd() {
      let left = parseMul();
      while (peek() && peek().t === "op" && (peek().v === "+" || peek().v === "-")) {
        const op = consume().v;
        left = { k: "bin", op, l: left, r: parseMul() };
      }
      return left;
    }

    function parseMul() {
      let left = parseUnary();
      while (peek() && peek().t === "op" && ["*", "/", "%"].includes(peek().v)) {
        const op = consume().v;
        left = { k: "bin", op, l: left, r: parseUnary() };
      }
      return left;
    }

    function parseUnary() {
      if (peek() && peek().t === "op" && (peek().v === "!" || peek().v === "-" || peek().v === "+")) {
        const op = consume().v;
        return { k: "un", op, arg: parseUnary() };
      }
      return parsePostfix();
    }

    function parsePostfix() {
      let node = parsePrimary();
      while (peek()) {
        if (peek().t === ".") {
          consume(".");
          const prop = consume("id").v;
          node = { k: "member", obj: node, prop, computed: false };
        } else if (peek().t === "[") {
          consume("[");
          const prop = parseTernary();
          consume("]");
          node = { k: "member", obj: node, prop, computed: true };
        } else if (peek().t === "(") {
          consume("(");
          const args = [];
          if (!peek() || peek().t !== ")") {
            args.push(parseTernary());
            while (peek() && peek().t === ",") {
              consume(",");
              args.push(parseTernary());
            }
          }
          consume(")");
          node = { k: "call", callee: node, args };
        } else {
          break;
        }
      }
      return node;
    }

    function parsePrimary() {
      const tok = peek();
      if (!tok) throw new Error("Unexpected end of expression: " + expr);
      if (tok.t === "(") {
        consume("(");
        const inner = parseTernary();
        consume(")");
        return inner;
      }
      if (tok.t === "[") {
        consume("[");
        const items = [];
        if (!peek() || peek().t !== "]") {
          items.push(parseTernary());
          while (peek() && peek().t === ",") {
            consume(",");
            items.push(parseTernary());
          }
        }
        consume("]");
        return { k: "arr", items };
      }
      if (tok.t === "str" || tok.t === "num") {
        consume();
        return { k: "lit", v: tok.v };
      }
      if (tok.t === "id") {
        consume();
        if (tok.v === "true") return { k: "lit", v: true };
        if (tok.v === "false") return { k: "lit", v: false };
        if (tok.v === "null") return { k: "lit", v: null };
        if (tok.v === "undefined") return { k: "lit", v: undefined };
        if (tok.v === "this") return { k: "this" };
        return { k: "id", name: tok.v };
      }
      throw new Error("Unsupported token " + tok.v + " in: " + expr);
    }

    const ast = parseTernary();
    if (pos !== tokens.length) {
      throw new Error("Trailing tokens in expression: " + expr);
    }
    AST_CACHE.set(key, ast);
    return ast;
  }

  const BLOCKED_PROPS = new Set(["__proto__", "constructor", "prototype"]);

  function evalAst(node, comp, scope) {
    switch (node.k) {
      case "lit": return node.v;
      case "this": return comp;
      case "arr": return node.items.map((it) => evalAst(it, comp, scope));
      case "id": {
        if (scope && Object.prototype.hasOwnProperty.call(scope, node.name)) {
          return scope[node.name];
        }
        return comp[node.name];
      }
      case "un": {
        const v = evalAst(node.arg, comp, scope);
        if (node.op === "!") return !v;
        if (node.op === "-") return -v;
        return +v;
      }
      case "bin": {
        if (node.op === "&&") return evalAst(node.l, comp, scope) && evalAst(node.r, comp, scope);
        if (node.op === "||") return evalAst(node.l, comp, scope) || evalAst(node.r, comp, scope);
        const l = evalAst(node.l, comp, scope);
        const r = evalAst(node.r, comp, scope);
        switch (node.op) {
          case "===": case "==": return l === r;
          case "!==": case "!=": return l !== r;
          case "<": return l < r;
          case ">": return l > r;
          case "<=": return l <= r;
          case ">=": return l >= r;
          case "+": return l + r;
          case "-": return l - r;
          case "*": return l * r;
          case "/": return l / r;
          case "%": return l % r;
          default: return undefined;
        }
      }
      case "cond":
        return evalAst(node.test, comp, scope) ? evalAst(node.cons, comp, scope) : evalAst(node.alt, comp, scope);
      case "member": {
        const obj = evalAst(node.obj, comp, scope);
        if (obj == null) return undefined;
        const prop = node.computed ? evalAst(node.prop, comp, scope) : node.prop;
        if (BLOCKED_PROPS.has(String(prop))) return undefined;
        return obj[prop];
      }
      case "call": {
        const args = node.args.map((a) => evalAst(a, comp, scope));
        if (node.callee.k === "member") {
          const receiver = evalAst(node.callee.obj, comp, scope);
          if (receiver == null) return undefined;
          const prop = node.callee.computed ? evalAst(node.callee.prop, comp, scope) : node.callee.prop;
          if (BLOCKED_PROPS.has(String(prop))) return undefined;
          const fn = receiver[prop];
          return typeof fn === "function" ? fn.apply(receiver, args) : undefined;
        }
        const fn = evalAst(node.callee, comp, scope);
        return typeof fn === "function" ? fn.apply(comp, args) : undefined;
      }
      default:
        return undefined;
    }
  }

  function evaluate(expr, comp, scope) {
    return evalAst(parseExpr(expr), comp, scope);
  }

  function xml(strings, ...values) {
    let raw = "";
    for (let i = 0; i < strings.length; i++) {
      raw += strings[i] + (i < values.length ? values[i] : "");
    }
    return raw.trim();
  }

  const SVG_NS = "http://www.w3.org/2000/svg";
  const SVG_TAGS = new Set(["svg", "g", "path", "rect", "circle", "line", "polyline", "polygon", "text", "tspan", "defs", "marker", "title"]);

  function parseTemplate(xmlString, doc) {
    const parser = new (doc.defaultView && doc.defaultView.DOMParser ? doc.defaultView.DOMParser : DOMParser)();
    const wrapped = "<t-root>" + xmlString + "</t-root>";
    const parsed = parser.parseFromString(wrapped, "application/xml");
    const err = parsed.querySelector("parsererror");
    if (err) {
      throw new Error("Owl 3 XML template error: " + err.textContent);
    }
    return parsed.documentElement;
  }

  class Component {
    constructor(props) {
      this.props = props || {};
      this.__disposers = [];
    }
    setup() {}
    __destroy() {
      for (const d of this.__disposers.splice(0)) {
        try { d(); } catch (_) {}
      }
    }
  }

  function renderNodes(xmlChildren, comp, scope, doc, inSvg) {
    const frag = doc.createDocumentFragment();
    const arr = Array.from(xmlChildren);
    let i = 0;
    while (i < arr.length) {
      const xnode = arr[i];
      if (xnode.nodeType === 3) {
        if (xnode.nodeValue) {
          frag.appendChild(doc.createTextNode(xnode.nodeValue));
        }
        i++;
        continue;
      }
      if (xnode.nodeType !== 1) {
        i++;
        continue;
      }
      if (xnode.hasAttribute("t-if")) {
        const branches = [{ cond: xnode.getAttribute("t-if"), node: xnode }];
        let j = i + 1;
        while (j < arr.length) {
          const next = arr[j];
          if (next.nodeType === 3 && !next.nodeValue.trim()) { j++; continue; }
          if (next.nodeType === 1 && next.hasAttribute("t-elif")) {
            branches.push({ cond: next.getAttribute("t-elif"), node: next });
            i = j;
            j++;
          } else if (next.nodeType === 1 && next.hasAttribute("t-else")) {
            branches.push({ cond: null, node: next });
            i = j;
            j++;
            break;
          } else {
            break;
          }
        }
        for (const b of branches) {
          if (b.cond === null || evaluate(b.cond, comp, scope)) {
            frag.appendChild(renderSingleElement(b.node, comp, scope, doc, inSvg, true));
            break;
          }
        }
        i++;
        continue;
      }
      if (xnode.hasAttribute("t-elif") || xnode.hasAttribute("t-else")) {
        i++;
        continue;
      }
      frag.appendChild(renderSingleElement(xnode, comp, scope, doc, inSvg, false));
      i++;
    }
    return frag;
  }

  function renderSingleElement(xnode, comp, scope, doc, inSvg, skipCond) {
    if (xnode.hasAttribute("t-foreach")) {
      const list = evaluate(xnode.getAttribute("t-foreach"), comp, scope) || [];
      const asName = xnode.getAttribute("t-as") || "item";
      const frag = doc.createDocumentFragment();
      const clone = xnode.cloneNode(true);
      clone.removeAttribute("t-foreach");
      clone.removeAttribute("t-as");
      clone.removeAttribute("t-key");
      Array.from(list).forEach((item, idx) => {
        const childScope = Object.assign({}, scope, {
          [asName]: item,
          [asName + "_index"]: idx,
          [asName + "_first"]: idx === 0,
          [asName + "_last"]: idx === list.length - 1,
        });
        frag.appendChild(renderSingleElement(clone, comp, childScope, doc, inSvg, skipCond));
      });
      return frag;
    }

    const tag = xnode.tagName;
    if (tag === "t") {
      if (xnode.hasAttribute("t-out")) {
        const val = evaluate(xnode.getAttribute("t-out"), comp, scope);
        return doc.createTextNode(val == null ? "" : String(val));
      }
      return renderNodes(xnode.childNodes, comp, scope, doc, inSvg);
    }

    const childComponents = comp.constructor.components || {};
    if (Object.prototype.hasOwnProperty.call(childComponents, tag)) {
      const ChildClass = childComponents[tag];
      const childProps = {};
      for (const attr of Array.from(xnode.attributes)) {
        if (attr.name.startsWith("t-")) continue;
        childProps[attr.name] = evaluate(attr.value, comp, scope);
      }
      const host = doc.createElement("div");
      host.style.display = "contents";
      const childInstance = mountComponent(ChildClass, host, { props: childProps, doc });
      comp.__disposers.push(() => childInstance.__destroy());
      return host;
    }

    const isSvg = inSvg || SVG_TAGS.has(tag);
    const el = isSvg ? doc.createElementNS(SVG_NS, tag) : doc.createElement(tag);

    for (const attr of Array.from(xnode.attributes)) {
      const name = attr.name;
      const val = attr.value;
      if (!skipCond && (name === "t-if" || name === "t-elif" || name === "t-else")) continue;
      if (name === "t-if" || name === "t-elif" || name === "t-else" || name === "t-key" || name === "t-out") continue;
      if (name.startsWith("t-att-")) {
        const targetAttr = name.slice(6);
        const computedVal = evaluate(val, comp, scope);
        if (computedVal !== false && computedVal != null) {
          el.setAttribute(targetAttr, computedVal === true ? "" : String(computedVal));
        }
      } else if (name === "t-model") {
        const sig = evaluate(val, comp, scope);
        if (sig && sig._isSignal) {
          const cur = sig();
          if (tag === "input" && el.type === "checkbox") {
            el.checked = Boolean(cur);
            el.addEventListener("change", (ev) => sig.set(Boolean(ev.target.checked)));
          } else {
            el.value = cur == null ? "" : String(cur);
            const evtName = tag === "select" ? "change" : "input";
            el.addEventListener(evtName, (ev) => {
              const target = ev.target;
              const start = typeof target.selectionStart === "number" ? target.selectionStart : null;
              const id = target.id;
              sig.set(target.value);
              if (id && start !== null) {
                const replacement = doc.getElementById(id);
                if (replacement) {
                  replacement.focus();
                  try { replacement.setSelectionRange(start, start); } catch (_) {}
                }
              }
            });
          }
        }
      } else if (name.startsWith("t-on-")) {
        const eventName = name.slice(5);
        el.addEventListener(eventName, (ev) => {
          const res = evaluate(val, comp, Object.assign({}, scope, { ev }));
          if (typeof res === "function") {
            res.call(comp, ev);
          }
        });
      } else {
        el.setAttribute(name, val);
      }
    }

    if (xnode.hasAttribute("t-out")) {
      const textVal = evaluate(xnode.getAttribute("t-out"), comp, scope);
      el.textContent = textVal == null ? "" : String(textVal);
    } else {
      el.appendChild(renderNodes(xnode.childNodes, comp, scope, doc, isSvg));
      if (tag === "select" && xnode.hasAttribute("t-model")) {
        const sig = evaluate(xnode.getAttribute("t-model"), comp, scope);
        if (sig && sig._isSignal) {
          el.value = String(sig.peek() ?? "");
        }
      }
    }
    return el;
  }

  function mountComponent(CompClass, target, options) {
    const opts = options || {};
    const doc = opts.doc || target.ownerDocument || document;
    const instance = new CompClass(opts.props || {});
    instance.setup();
    const tplRoot = parseTemplate(CompClass.template, doc);
    const stop = effect(function () {
      const activeEl = doc.activeElement;
      const activeId = activeEl && activeEl.id ? activeEl.id : null;
      const selStart = activeEl && typeof activeEl.selectionStart === "number" ? activeEl.selectionStart : null;
      const frag = renderNodes(tplRoot.childNodes, instance, {}, doc, false);
      target.replaceChildren(frag);
      if (activeId) {
        const nextEl = doc.getElementById(activeId);
        if (nextEl) {
          nextEl.focus();
          if (selStart !== null) {
            try { nextEl.setSelectionRange(selStart, selStart); } catch (_) {}
          }
        }
      }
    });
    instance.__disposers.push(stop);
    return instance;
  }

  function mount(CompClass, target, options) {
    return mountComponent(CompClass, target, options);
  }

  const api = { Component, signal, computed, effect, xml, mount, evaluate };
  global.owl3 = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);
