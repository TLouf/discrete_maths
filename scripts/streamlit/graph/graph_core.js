/*
  Shared core of the graph pages (graph_editor.html, centrality.html):
  graph state and editing, mouse interaction, drawing, algorithms and example graphs.

  A page loads this file, calls `setRenderer(fn)` with the function that redraws
  everything, attaches the editor to its SVG elements with `attachEditor(svg)`,
  and draws graphs with `drawGraph(svg, highlights)`.
*/
"use strict";

// ------------------------------------------------------------------------- //
// Constants                                                                 //
// ------------------------------------------------------------------------- //

const R = 17;                       // default vertex radius (SVG units)
const W = 800, H = 600;             // SVG viewBox size
const PALETTE = ["#cfe2ff", "#ffd8a8", "#c7ebd0", "#f8d0d6", "#e0d4f5", "#fff0b3",
                 "#c9ecf2", "#fbd3ec", "#dcefc6", "#e5e7eb"];
const ACCENT = "#3366cc", ACCENT_LIGHT = "#e8eef9", EDGE = "#7a8699", BAD = "#d93025", PATH = "#e8710a";

const $ = (id) => document.getElementById(id);

// ------------------------------------------------------------------------- //
// State and editing                                                         //
// ------------------------------------------------------------------------- //

// Vertices: {id, x, y, name?}; edges: [tail, head] pairs (unordered when undirected).
let state = { directed: false, vertices: [], edges: [] };
let selected = null;   // id of the selected vertex
const undoStack = [];   // (not `history`, which is a browser global)
let renderer = () => {};

function setRenderer(fn) { renderer = fn; }
function update() { renderer(); }

function snapshot() {
  undoStack.push(JSON.stringify(state));
  if (undoStack.length > 300) undoStack.shift();
}

function undo() {
  if (!undoStack.length) return;
  state = JSON.parse(undoStack.pop());
  if ($("directed")) $("directed").checked = state.directed;
  selected = null;
  update();
}

function vertexById(id) { return state.vertices.find((v) => v.id === id); }

/** Display name of a vertex: its name if it has one, its number otherwise. */
function vlabel(id) {
  const v = vertexById(id);
  return v && v.name ? v.name : String(id);
}

function sameEdge([a, b], u, v) {
  return state.directed ? a === u && b === v : (a === u && b === v) || (a === v && b === u);
}

function hasEdge(u, v) { return state.edges.some((e) => sameEdge(e, u, v)); }

function addVertex(x, y) {
  snapshot();
  const id = state.vertices.reduce((m, v) => Math.max(m, v.id), 0) + 1;
  state.vertices.push({ id, x, y });
  update();
}

function removeVertex(id) {
  snapshot();
  state.vertices = state.vertices.filter((v) => v.id !== id);
  state.edges = state.edges.filter(([a, b]) => a !== id && b !== id);
  if (selected === id) selected = null;
  update();
}

function toggleEdge(u, v) {
  if (u === v) return;  // simple graphs: no self-loops
  snapshot();
  if (hasEdge(u, v)) state.edges = state.edges.filter((e) => !sameEdge(e, u, v));
  else state.edges.push([u, v]);
  update();
}

function removeEdge(u, v) {
  snapshot();
  state.edges = state.edges.filter((e) => !sameEdge(e, u, v));
  update();
}

function clearGraph() {
  snapshot();
  state.vertices = [];
  state.edges = [];
  selected = null;
  update();
}

function setDirected(directed) {
  if (directed === state.directed) return;
  snapshot();
  if (directed) {
    // An undirected edge {u, v} becomes the two arcs (u, v) and (v, u).
    state.edges = state.edges.flatMap(([a, b]) => [[a, b], [b, a]]);
  } else {
    // Keep the underlying undirected graph.
    const seen = new Set();
    state.edges = state.edges.filter(([a, b]) => {
      const k = a < b ? `${a}-${b}` : `${b}-${a}`;
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    });
  }
  state.directed = directed;
  update();
}

function edgeKey(u, v) { return state.directed ? `${u}>${v}` : (u < v ? `${u}-${v}` : `${v}-${u}`); }

/** Keys of the edges along a sequence of vertices (closed: back to the start). */
function pathEdges(vs, closed = false) {
  const keys = new Set();
  for (let i = 0; i + 1 < vs.length; i++) keys.add(edgeKey(vs[i], vs[i + 1]));
  if (closed && vs.length > 2) keys.add(edgeKey(vs[vs.length - 1], vs[0]));
  return keys;
}

// ------------------------------------------------------------------------- //
// Graph algorithms                                                          //
// ------------------------------------------------------------------------- //

/** Adjacency sets: out-, in- and undirected neighbourhoods. */
function adjacency() {
  const ids = state.vertices.map((v) => v.id).sort((a, b) => a - b);
  const mk = () => new Map(ids.map((i) => [i, new Set()]));
  const out = mk(), inn = mk(), und = mk();
  for (const [a, b] of state.edges) {
    out.get(a).add(b); inn.get(b).add(a);
    und.get(a).add(b); und.get(b).add(a);
    if (!state.directed) { out.get(b).add(a); inn.get(a).add(b); }
  }
  return { ids, out, inn, und };
}

/** Breadth-first search: distances, BFS-tree parents and numbers of shortest paths. */
function bfs(adj, s) {
  const dist = new Map([[s, 0]]), parent = new Map([[s, null]]), sigma = new Map([[s, 1]]);
  const queue = [s];
  for (let i = 0; i < queue.length; i++) {
    const u = queue[i];
    for (const w of adj.get(u)) {
      if (!dist.has(w)) { dist.set(w, dist.get(u) + 1); parent.set(w, u); sigma.set(w, 0); queue.push(w); }
      if (dist.get(w) === dist.get(u) + 1) sigma.set(w, sigma.get(w) + sigma.get(u));
    }
  }
  return { dist, parent, sigma, order: queue };
}

function components(ids, adj) {
  const comp = new Map(), comps = [];
  for (const s of ids) {
    if (comp.has(s)) continue;
    const members = [...bfs(adj, s).dist.keys()].sort((a, b) => a - b);
    members.forEach((v) => comp.set(v, comps.length));
    comps.push(members);
  }
  return { comp, comps };
}

/** Strongly connected components: u and v are together iff each reaches the other. */
function strongComponents(ids, out) {
  const reach = new Map(ids.map((v) => [v, bfs(out, v).dist]));
  const comp = new Map(), comps = [];
  for (const s of ids) {
    if (comp.has(s)) continue;
    const members = ids.filter((v) => !comp.has(v) && reach.get(s).has(v) && reach.get(v).has(s));
    members.forEach((v) => comp.set(v, comps.length));
    comps.push(members);
  }
  return { comp, comps };
}

/** 2-colouring by BFS; if impossible, an odd cycle (list of vertices). */
function bipartition(ids, und) {
  const colour = new Map();
  for (const s of ids) {
    if (colour.has(s)) continue;
    const { dist, parent } = bfs(und, s);
    for (const [v, d] of dist) colour.set(v, d % 2);
    for (const u of dist.keys()) {
      for (const w of und.get(u)) {
        if (colour.get(u) !== colour.get(w)) continue;
        // u and w are at the same BFS depth: join their paths to the root.
        const up = (x) => { const p = [x]; while (parent.get(x) !== null) { x = parent.get(x); p.push(x); } return p; };
        const pu = up(u), pw = up(w);
        const onPu = new Set(pu);
        const lca = pw.find((x) => onPu.has(x));
        const cycle = [...pu.slice(0, pu.indexOf(lca) + 1), ...pw.slice(0, pw.indexOf(lca)).reverse()];
        return { ok: false, cycle };
      }
    }
  }
  return { ok: true, colour };
}

/** Longest shortest path, or null if some vertex can't reach another. */
function diameter(ids, adj) {
  let best = { length: 0, path: ids.length ? [ids[0]] : [] };
  for (const s of ids) {
    const { dist, parent } = bfs(adj, s);
    if (dist.size < ids.length) return null;
    for (const [v, d] of dist) {
      if (d > best.length) {
        const path = [v];
        let x = v;
        while (parent.get(x) !== null) { x = parent.get(x); path.push(x); }
        best = { length: d, path: path.reverse() };
      }
    }
  }
  return best;
}

/** Local clustering: (edges among the neighbours) / C(k, 2), undirected graphs. */
function clustering(ids, und) {
  const local = new Map();
  let closed = 0, triads = 0;
  for (const u of ids) {
    const nb = [...und.get(u)], k = nb.length;
    let links = 0;
    for (let i = 0; i < k; i++) for (let j = i + 1; j < k; j++) if (und.get(nb[i]).has(nb[j])) links++;
    const pairs = (k * (k - 1)) / 2;
    local.set(u, { links, pairs, value: pairs ? links / pairs : null });
    closed += links; triads += pairs;
  }
  return { local, global: triads ? closed / triads : null, closed, triads };
}

// ------------------------------------------------------------------------- //
// Drawing                                                                   //
// ------------------------------------------------------------------------- //

const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs = {}, parent = null) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

/** Arrowhead marker of a given colour (one per colour, shared by all SVGs of the page). */
const markerIds = new Map();
function marker(colour) {
  if (markerIds.has(colour)) return markerIds.get(colour);
  let defs = $("marker-defs");
  if (!defs) {
    const holder = el("svg", { width: 0, height: 0, style: "position:absolute", "aria-hidden": "true" }, document.body);
    defs = el("defs", { id: "marker-defs" }, holder);
  }
  const id = `arrow${markerIds.size}`;
  const m = el("marker", { id, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 11, markerHeight: 11,
                           orient: "auto-start-reverse", markerUnits: "userSpaceOnUse" }, defs);
  el("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: colour }, m);
  markerIds.set(colour, id);
  return id;
}

/**
 * Draw the current graph in an SVG element.
 * hl (all optional): fill (vertex id -> colour), radius (id -> radius),
 * sub (id -> small text under the vertex), ring (id -> outline colour),
 * edges (edge key -> colour), edgeWidth (edge key -> stroke width),
 * edgeLabels (edge key -> text written in the middle of the edge, e.g. a weight).
 */
function drawGraph(svgEl, hl = {}) {
  const fill = hl.fill || new Map(), radius = hl.radius || new Map(), sub = hl.sub || new Map();
  const ring = hl.ring || new Map(), edges = hl.edges || new Map(), width = hl.edgeWidth || new Map();
  const labels = hl.edgeLabels || new Map();
  let eg = svgEl.querySelector("g.edges"), lg = svgEl.querySelector("g.edge-labels"), vg = svgEl.querySelector("g.vertices");
  if (!eg) {
    eg = el("g", { class: "edges" }, svgEl);
    lg = el("g", { class: "edge-labels" }, svgEl);
    vg = el("g", { class: "vertices" }, svgEl);
  }
  eg.replaceChildren(); lg.replaceChildren(); vg.replaceChildren();
  const rad = (id) => radius.get(id) ?? R;

  for (const [a, b] of state.edges) {
    const p = vertexById(a), q = vertexById(b);
    const dx = q.x - p.x, dy = q.y - p.y, len = Math.hypot(dx, dy) || 1;
    const ux = dx / len, uy = dy / len;
    // Two opposite arcs are drawn side by side.
    const off = state.directed && hasEdge(b, a) ? 5 : 0;
    const ox = -uy * off, oy = ux * off;
    const end = rad(b) + (state.directed ? 2 : 0);
    const x1 = p.x + ux * rad(a) + ox, y1 = p.y + uy * rad(a) + oy;
    const x2 = q.x - ux * end + ox, y2 = q.y - uy * end + oy;
    const key = edgeKey(a, b);
    const colour = edges.get(key);
    const stroke = colour || EDGE;
    const line = el("line", { x1, y1, x2, y2, stroke, "stroke-width": width.get(key) ?? (colour ? 4 : 2),
                              "stroke-linecap": "round" }, eg);
    if (state.directed) line.setAttribute("marker-end", `url(#${marker(stroke)})`);
    const hit = el("line", { x1, y1, x2, y2, class: "edge-hit" }, eg);
    hit.dataset.edge = `${a},${b}`;
    el("title", {}, hit).textContent = state.directed ? `(${vlabel(a)}, ${vlabel(b)})` : `{${vlabel(a)}, ${vlabel(b)}}`;
    if (labels.has(key)) {
      el("text", { class: "edge-label", x: (x1 + x2) / 2, y: (y1 + y2) / 2 }, lg).textContent = labels.get(key);
    }
  }

  for (const v of state.vertices) {
    const g = el("g", { class: "vertex", transform: `translate(${v.x},${v.y})` }, vg);
    g.dataset.vertex = v.id;
    const isSel = v.id === selected;
    const r = rad(v.id);
    el("circle", { r, fill: fill.get(v.id) || ACCENT_LIGHT,
                   stroke: isSel ? PATH : ring.get(v.id) || ACCENT,
                   "stroke-width": isSel || ring.has(v.id) ? 4 : 2 }, g);
    el("text", { fill: "#1a1a1a" }, g).textContent = vlabel(v.id);
    if (sub.has(v.id)) el("text", { class: "sub", y: r + 11 }, g).textContent = sub.get(v.id);
  }
}

// ------------------------------------------------------------------------- //
// Example graphs                                                            //
// ------------------------------------------------------------------------- //

function circlePos(i, n, r = 220, cx = W / 2, cy = H / 2) {
  const t = -Math.PI / 2 + (2 * Math.PI * i) / n;
  return { x: cx + r * Math.cos(t), y: cy + r * Math.sin(t) };
}

/** Vertices {id, x, y, name?} and edges of an example graph. */
function presetGraph(name, n = 5, m = 3, p = 0.3) {
  const V = [], E = [];
  const add = (x, y, label) => { V.push({ id: V.length + 1, x, y, ...(label ? { name: label } : {}) }); return V.length; };
  const ring = (k, r = 220) => { for (let i = 0; i < k; i++) { const q = circlePos(i, k, r); add(q.x, q.y); } };
  switch (name) {
    case "complete":
      ring(n);
      for (let i = 1; i <= n; i++) for (let j = i + 1; j <= n; j++) E.push([i, j]);
      break;
    case "cycle":
      ring(n);
      for (let i = 1; i <= n; i++) if (n > 2 || i < n) E.push([i, (i % n) + 1]);
      break;
    case "path":
      for (let i = 0; i < n; i++) add(100 + (600 * i) / Math.max(1, n - 1), H / 2 + (i % 2 ? 40 : -40));
      for (let i = 1; i < n; i++) E.push([i, i + 1]);
      break;
    case "wheel": {
      const hub = add(W / 2, H / 2);
      for (let i = 0; i < n; i++) { const q = circlePos(i, n); add(q.x, q.y); }
      for (let i = 0; i < n; i++) { E.push([hub, i + 2]); if (n > 2) E.push([i + 2, ((i + 1) % n) + 2]); }
      break;
    }
    case "star": {
      const hub = add(W / 2, H / 2);
      for (let i = 0; i < n - 1; i++) { const q = circlePos(i, n - 1); add(q.x, q.y); E.push([hub, i + 2]); }
      break;
    }
    case "bipartite":
      for (let i = 0; i < m; i++) add(250, H / 2 + (i - (m - 1) / 2) * 70);
      for (let j = 0; j < n; j++) add(550, H / 2 + (j - (n - 1) / 2) * 70);
      for (let i = 1; i <= m; i++) for (let j = 1; j <= n; j++) E.push([i, m + j]);
      break;
    case "cube": {
      const pts = [[250, 150], [550, 150], [550, 450], [250, 450], [330, 230], [470, 230], [470, 370], [330, 370]];
      pts.forEach(([x, y]) => add(x, y));
      for (let i = 0; i < 4; i++) { E.push([i + 1, ((i + 1) % 4) + 1]); E.push([i + 5, ((i + 1) % 4) + 5]); E.push([i + 1, i + 5]); }
      break;
    }
    case "petersen":
      ring(5, 230);
      for (let i = 0; i < 5; i++) { const q = circlePos(i, 5, 105); add(q.x, q.y); }
      for (let i = 0; i < 5; i++) {
        E.push([i + 1, ((i + 1) % 5) + 1]);
        E.push([i + 1, i + 6]);
        E.push([i + 6, ((i + 2) % 5) + 6]);
      }
      break;
    case "two":
      add(160, 200); add(300, 200); add(230, 330);
      E.push([1, 2], [2, 3], [3, 1]);
      add(450, 300); add(550, 220); add(650, 300); add(600, 420);
      E.push([4, 5], [5, 6], [6, 7]);
      break;
    case "kite":
      // Krackhardt's kite: a classic example where degree, closeness and
      // betweenness single out three different vertices.
      [["Andre", 300, 110], ["Beverly", 500, 110], ["Carol", 190, 220], ["Diane", 400, 220],
       ["Ed", 610, 220], ["Fernando", 300, 330], ["Garth", 500, 330], ["Heather", 400, 420],
       ["Ike", 400, 500], ["Jane", 400, 575]].forEach(([nm, x, y]) => add(x, y, nm));
      E.push([1, 2], [1, 3], [1, 4], [1, 6], [2, 4], [2, 5], [2, 7], [3, 4], [3, 6], [4, 5],
             [4, 6], [4, 7], [5, 7], [6, 7], [6, 8], [7, 8], [8, 9], [9, 10]);
      break;
    case "bridge": {
      // Two groups of n vertices, joined through a single "broker" vertex.
      const k = Math.max(3, Math.min(n, 8));
      for (let i = 0; i < k; i++) { const q = circlePos(i, k, 120, 190, H / 2); add(q.x, q.y); }
      const broker = add(W / 2, H / 2);
      for (let i = 0; i < k; i++) { const q = circlePos(i, k, 120, W - 190, H / 2); add(q.x, q.y); }
      for (let i = 1; i <= k; i++) for (let j = i + 1; j <= k; j++) { E.push([i, j]); E.push([broker + i, broker + j]); }
      // Connect the broker to the closest vertex of each group.
      const closest = (from, to) => {
        let best = from;
        for (let i = from; i <= to; i++) if (Math.abs(V[i - 1].x - W / 2) < Math.abs(V[best - 1].x - W / 2)) best = i;
        return best;
      };
      E.push([closest(1, k), broker], [broker, closest(broker + 1, broker + k)]);
      break;
    }
    case "random":
      ring(n);
      for (let i = 1; i <= n; i++) for (let j = i + 1; j <= n; j++) if (Math.random() < p) E.push([i, j]);
      break;
  }
  return { V, E };
}

/** Load the example chosen in the page's #preset select (and #param-n/m/p inputs, if any). */
function loadPreset() {
  const num = (id, dflt) => ($(id) ? Number($(id).value) : dflt);
  const clampInt = (x, lo, hi) => Math.min(hi, Math.max(lo, Math.round(Number(x) || lo)));
  const n = clampInt(num("param-n", 5), 1, 20);
  const m = clampInt(num("param-m", 3), 1, 10);
  const p = Math.min(1, Math.max(0, num("param-p", 0.3) || 0));
  const { V, E } = presetGraph($("preset").value, n, m, p);
  snapshot();
  state.vertices = V;
  // In directed mode, each edge becomes a single arc from the smaller label.
  state.edges = E.map(([a, b]) => [a, b]);
  selected = null;
  update();
}

function circleLayout() {
  snapshot();
  const vs = [...state.vertices].sort((a, b) => a.id - b.id);
  vs.forEach((v, i) => Object.assign(v, circlePos(i, vs.length)));
  update();
}

// ------------------------------------------------------------------------- //
// Mouse and keyboard interaction                                            //
// ------------------------------------------------------------------------- //

/**
 * Make an SVG element an editor of the graph:
 * click on empty space adds a vertex, clicking two vertices toggles the edge
 * between them, dragging moves a vertex, right-click or shift-click deletes.
 */
function attachEditor(svgEl) {
  let drag = null;

  const toSvg = (evt) => {
    const pt = svgEl.createSVGPoint();
    pt.x = evt.clientX; pt.y = evt.clientY;
    const q = pt.matrixTransform(svgEl.getScreenCTM().inverse());
    return { x: Math.min(W - R, Math.max(R, q.x)), y: Math.min(H - R, Math.max(R, q.y)) };
  };

  svgEl.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    const v = e.target.closest("[data-vertex]");
    const edge = v ? null : e.target.closest("[data-edge]");
    drag = { id: v ? Number(v.dataset.vertex) : null, edge: edge ? edge.dataset.edge : null,
             start: toSvg(e), moved: false };
    svgEl.setPointerCapture(e.pointerId);
  });

  svgEl.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const pt = toSvg(e);
    if (!drag.moved && Math.hypot(pt.x - drag.start.x, pt.y - drag.start.y) > 4) {
      drag.moved = true;
      if (drag.id !== null) snapshot();
    }
    if (drag.moved && drag.id !== null) {
      Object.assign(vertexById(drag.id), pt);
      update();
    }
  });

  svgEl.addEventListener("pointerup", (e) => {
    if (!drag) return;
    const d = drag;
    drag = null;
    if (d.moved) return;
    if (d.edge !== null) {
      if (e.shiftKey) { const [a, b] = d.edge.split(",").map(Number); removeEdge(a, b); }
    } else if (d.id === null) {
      // Click on empty space: deselect, or add a vertex.
      if (selected !== null) { selected = null; update(); }
      else addVertex(d.start.x, d.start.y);
    } else if (e.shiftKey) {
      removeVertex(d.id);
    } else if (selected === null) {
      selected = d.id; update();
    } else if (selected === d.id) {
      selected = null; update();
    } else {
      // The clicked vertex becomes the selected one, so paths can be drawn click by click.
      const from = selected;
      selected = d.id;
      toggleEdge(from, d.id);
    }
  });

  svgEl.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    const v = e.target.closest("[data-vertex]");
    if (v) { removeVertex(Number(v.dataset.vertex)); return; }
    const edge = e.target.closest("[data-edge]");
    if (edge) { const [a, b] = edge.dataset.edge.split(",").map(Number); removeEdge(a, b); }
  });
}

document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, select, textarea")) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); }
  else if (e.key === "Escape") { selected = null; update(); }
  else if ((e.key === "Delete" || e.key === "Backspace") && selected !== null) { removeVertex(selected); }
});

/** Wire the usual toolbar buttons, if the page has them. */
function bindToolbar() {
  const on = (id, evt, fn) => { if ($(id)) $(id).addEventListener(evt, fn); };
  on("directed", "change", (e) => setDirected(e.target.checked));
  on("load", "click", loadPreset);
  on("circle", "click", circleLayout);
  on("undo", "click", undo);
  on("clear", "click", clearGraph);
}
