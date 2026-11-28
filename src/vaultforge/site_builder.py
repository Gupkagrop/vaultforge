"""Генератор статического доступного веб-портала базы знаний VaultForge."""

from __future__ import annotations

import json
from pathlib import Path

from vaultforge.models import AuditReport, BuildManifest, Flashcard, VaultGraph

_STYLES_CSS = """\
:root {
  --bg-light: #f8fafc;
  --bg-dark: #0b1120;
  --surface-light: #ffffff;
  --surface-dark: #111a2e;
  --muted-light: #eaeff3;
  --muted-dark: #1b2742;
  --text-light: #1e293b;
  --text-dark: #e2e8f0;
  --text-sub-light: #475569;
  --text-sub-dark: #94a3b8;
  --border-light: #cbd5e1;
  --border-dark: #29354d;
  --accent-light: #2563eb;
  --accent-dark: #60a5fa;
  --on-accent-light: #ffffff;
  --on-accent-dark: #071226;
  --ok-light: #15803d;
  --ok-dark: #4ade80;
  --warn-light: #b45309;
  --warn-dark: #fbbf24;
  --err-light: #dc2626;
  --err-dark: #f87171;

  --bg: var(--bg-light);
  --surface: var(--surface-light);
  --muted: var(--muted-light);
  --text: var(--text-light);
  --text-sub: var(--text-sub-light);
  --border: var(--border-light);
  --accent: var(--accent-light);
  --on-accent: var(--on-accent-light);
  --ok: var(--ok-light);
  --warn: var(--warn-light);
  --err: var(--err-light);
  --radius: 10px;
  --shadow: 0 1px 3px rgb(15 23 42 / 0.08);
  color-scheme: light dark;
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: var(--bg-dark);
    --surface: var(--surface-dark);
    --muted: var(--muted-dark);
    --text: var(--text-dark);
    --text-sub: var(--text-sub-dark);
    --border: var(--border-dark);
    --accent: var(--accent-dark);
    --on-accent: var(--on-accent-dark);
    --ok: var(--ok-dark);
    --warn: var(--warn-dark);
    --err: var(--err-dark);
  }
}

@supports (color: light-dark(white, black)) {
  :root {
    --bg: light-dark(var(--bg-light), var(--bg-dark));
    --surface: light-dark(var(--surface-light), var(--surface-dark));
    --muted: light-dark(var(--muted-light), var(--muted-dark));
    --text: light-dark(var(--text-light), var(--text-dark));
    --text-sub: light-dark(var(--text-sub-light), var(--text-sub-dark));
    --border: light-dark(var(--border-light), var(--border-dark));
    --accent: light-dark(var(--accent-light), var(--accent-dark));
    --on-accent: light-dark(var(--on-accent-light), var(--on-accent-dark));
    --ok: light-dark(var(--ok-light), var(--ok-dark));
    --warn: light-dark(var(--warn-light), var(--warn-dark));
    --err: light-dark(var(--err-light), var(--err-dark));
  }
}

:root:has(> head > meta[name="color-scheme"][content="dark"]) {
  color-scheme: dark;
}

:root:has(> head > meta[name="color-scheme"][content="light"]) {
  color-scheme: light;
}

* {
  box-sizing: border-box;
}

html {
  accent-color: var(--accent);
}

body {
  margin: 0;
  font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.55;
}

code, pre {
  font-family: "JetBrains Mono", "Fira Code", ui-monospace, monospace;
}

[hidden] {
  display: none !important;
}

.visually-hidden:where(:not(:focus-within, :active)) {
  position: absolute !important;
  clip-path: inset(50%) !important;
  overflow: hidden !important;
  width: 1px !important;
  height: 1px !important;
  margin: -1px !important;
  padding: 0 !important;
  border: 0 !important;
  white-space: nowrap !important;
}

.skip-link:focus {
  position: fixed;
  top: 12px;
  left: 12px;
  z-index: 1000;
  padding: 10px 14px;
  border-radius: var(--radius);
  background: var(--accent);
  color: var(--on-accent);
  font-weight: 600;
  text-decoration: none;
}

:where(a:any-link, button, input, select, [tabindex="0"]):focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 2px;
}

.container {
  max-width: 1240px;
  margin: 0 auto;
  padding: 20px;
}

.topbar {
  border-bottom: 1px solid var(--border);
  background: var(--surface);
}

.topbar-inner {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
  justify-content: space-between;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand h1 {
  margin: 0;
  font-size: 1.25rem;
  letter-spacing: -0.02em;
}

.subtitle {
  margin: 0;
  font-size: 0.875rem;
  color: var(--text-sub);
}

.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.nav-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

button {
  min-block-size: 38px;
  padding: 8px 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
  color: var(--text);
  font: inherit;
  font-size: 0.9rem;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

button:hover {
  background: var(--muted);
}

button[aria-pressed="true"],
button.primary {
  background: var(--accent);
  color: var(--on-accent);
  border-color: var(--accent);
}

.theme-icon-dark,
.theme-icon-light {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

@media (prefers-color-scheme: light) {
  :root:not(:has(> head > meta[name="color-scheme"][content="dark"])) .theme-icon-light {
    display: none;
  }
}

@media (prefers-color-scheme: dark) {
  :root:not(:has(> head > meta[name="color-scheme"][content="light"])) .theme-icon-dark {
    display: none;
  }
}

:root:has(> head > meta[name="color-scheme"][content="dark"]) .theme-icon-dark {
  display: none;
}

:root:has(> head > meta[name="color-scheme"][content="light"]) .theme-icon-light {
  display: none;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  margin: 20px 0;
}

.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px;
  box-shadow: var(--shadow);
}

.metric-label {
  font-size: 0.8rem;
  color: var(--text-sub);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.metric-value {
  margin-top: 6px;
  font-size: 1.5rem;
  font-weight: 700;
}

.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  border: 1px solid var(--border);
  background: var(--muted);
}

.badge.ok { color: var(--ok); }
.badge.warn { color: var(--warn); }
.badge.err { color: var(--err); }

.workspace-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(300px, 1fr);
  gap: 16px;
  align-items: start;
}

@media (max-width: 960px) {
  .workspace-grid {
    grid-template-columns: 1fr;
  }
}

.graph-box {
  width: 100%;
  overflow: auto;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: var(--bg);
}

.graph-svg {
  display: block;
  width: 100%;
  height: auto;
  min-height: 400px;
}

.graph-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
  align-items: center;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--border);
  background: var(--bg);
  font-size: 0.85rem;
  color: var(--text-sub);
}

.legend-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.legend-icon {
  display: block;
  flex-shrink: 0;
}

.legend-icon .edge-wikilink {
  stroke-opacity: 0.85;
}

.legend-icon .edge-suggested {
  stroke-opacity: 0.95;
}

.graph-edge {
  transition: opacity 0.16s ease, stroke-opacity 0.16s ease, stroke-width 0.16s ease;
}

.edge-wikilink {
  stroke: var(--text-sub);
  stroke-opacity: 0.55;
  stroke-width: 1.8;
}

.edge-suggested {
  stroke: var(--warn);
  stroke-opacity: 0.75;
  stroke-width: 1.6;
  stroke-dasharray: 5 4;
}

.graph-edge.edge-wikilink[data-active="true"] {
  stroke: var(--accent);
  stroke-opacity: 0.95;
  stroke-width: 2.8;
}

.graph-edge.edge-suggested[data-active="true"] {
  stroke: var(--warn);
  stroke-opacity: 1;
  stroke-width: 2.6;
}

.graph-edge[data-dim="true"] {
  stroke-opacity: 0.14;
}

.node-group {
  cursor: pointer;
  transition: opacity 0.16s ease;
}

.node-circle {
  fill: var(--surface);
  stroke: var(--accent);
  stroke-width: 2.2;
  transition: fill 0.16s ease, stroke 0.16s ease, stroke-width 0.16s ease;
}

.node-group[data-selected="true"] .node-circle {
  fill: var(--accent);
  stroke: var(--text);
  stroke-width: 3;
}

.node-group[data-neighbor="true"] .node-circle {
  fill: var(--muted);
  stroke: var(--accent);
  stroke-width: 2.8;
}

.node-group[data-dim="true"] {
  opacity: 0.28;
}

.node-group[data-dim="true"]:hover,
.node-group[data-dim="true"]:focus-visible {
  opacity: 0.88;
}

.node-group:hover .node-circle,
.node-group:focus-visible .node-circle {
  stroke-width: 3;
}

.node-label {
  fill: var(--text);
  font-size: 11px;
  font-weight: 600;
  text-anchor: middle;
  pointer-events: none;
}

.node-group[data-selected="true"] .node-label {
  font-weight: 700;
}

.headings-list {
  margin: 6px 0 12px;
  padding-left: 20px;
}

.inspector-actions {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
  align-items: end;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
  min-width: 210px;
}

.field label {
  font-size: 0.85rem;
  font-weight: 600;
}

input[type="search"], select {
  min-block-size: 38px;
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--bg);
  color: var(--text);
  font: inherit;
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 8px 0;
}

.flashcard-stage {
  max-width: 680px;
  margin: 0 auto;
}

.flashcard-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.flashcard-body {
  min-height: 180px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 12px;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}

th, td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--text-sub);
  font-weight: 600;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition: none !important;
    animation: none !important;
  }
}
"""

_APP_JS = """\
(() => {
  const dataEl = document.getElementById("vaultforge-data");
  if (!dataEl) return;
  const DATA = JSON.parse(dataEl.textContent || "{}");
  const { graph, audit, flashcards, manifest } = DATA;

  const metaScheme = document.querySelector('meta[name="color-scheme"]');
  const themeBtn = document.getElementById("theme-toggle");
  const liveStatus = document.getElementById("live-status");

  function announce(msg) {
    if (liveStatus) liveStatus.textContent = msg;
  }

  function currentSystemDark() {
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function resolveRenderedScheme() {
    const stored = safeGetStorage("color-scheme");
    if (stored === "light" || stored === "dark") return stored;
    return currentSystemDark() ? "dark" : "light";
  }

  function safeGetStorage(key) {
    try { return localStorage.getItem(key); } catch { return null; }
  }

  function safeSetStorage(key, val) {
    try {
      if (val === null) localStorage.removeItem(key);
      else localStorage.setItem(key, val);
    } catch { /* игнорируем блокировку хранилища */ }
  }

  if (themeBtn && metaScheme) {
    themeBtn.addEventListener("click", () => {
      const target = resolveRenderedScheme() === "dark" ? "light" : "dark";
      const systemScheme = currentSystemDark() ? "dark" : "light";
      if (target === systemScheme) {
        safeSetStorage("color-scheme", null);
        metaScheme.content = "light dark";
      } else {
        safeSetStorage("color-scheme", target);
        metaScheme.content = target;
      }
      announce(`Тема переключена: ${target}`);
    });
    window.addEventListener("storage", (ev) => {
      if (ev.key === "color-scheme") {
        metaScheme.content = ev.newValue ?? "light dark";
      }
    });
  }

  const views = ["graph", "notes", "flashcards", "audit"];
  const tabButtons = document.querySelectorAll("[data-view-btn]");
  function switchView(name) {
    for (const view of views) {
      const panel = document.getElementById(`view-${view}`);
      if (panel) panel.hidden = view !== name;
    }
    for (const btn of tabButtons) {
      btn.setAttribute("aria-pressed", btn.dataset.viewBtn === name ? "true" : "false");
    }
  }
  for (const btn of tabButtons) {
    btn.addEventListener("click", () => switchView(btn.dataset.viewBtn));
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearAndAppend(container, children) {
    container.replaceChildren(...children);
  }

  let selectedSlug = graph.nodes[0]?.id ?? null;
  let activeNoteSlugFilter = null;
  let fcIndex = 0;
  let fcRevealed = false;
  let drawFlashcards = () => {};

  function setFlashcardFilter(slug) {
    activeNoteSlugFilter = slug || null;
    fcIndex = 0;
    fcRevealed = false;
    drawFlashcards();
    if (activeNoteSlugFilter) {
      const node = graph.nodes.find((n) => n.id === activeNoteSlugFilter);
      announce(`Фильтр карточек: ${node ? node.label : activeNoteSlugFilter}`);
    } else {
      announce("Фильтр карточек сброшен: показаны все карточки");
    }
  }

  function renderInspector(slug) {
    const node = graph.nodes.find((n) => n.id === slug);
    const box = document.getElementById("node-inspector");
    if (!box || !node) return;
    selectedSlug = slug;

    const neighbors = new Set();
    for (const edge of graph.edges) {
      if (edge.source === slug && edge.target !== slug) {
        neighbors.add(edge.target);
      } else if (edge.target === slug && edge.source !== slug) {
        neighbors.add(edge.source);
      }
    }

    for (const group of document.querySelectorAll(".node-group")) {
      const nodeSlug = group.dataset.slug;
      const isSelected = nodeSlug === slug;
      const isNeighbor = !isSelected && neighbors.has(nodeSlug);
      group.dataset.selected = isSelected ? "true" : "false";
      group.dataset.neighbor = isNeighbor ? "true" : "false";
      group.dataset.dim = !isSelected && !isNeighbor ? "true" : "false";
    }

    for (const edgeEl of document.querySelectorAll(".graph-edge")) {
      const isIncident = edgeEl.dataset.source === slug || edgeEl.dataset.target === slug;
      edgeEl.dataset.active = isIncident ? "true" : "false";
      edgeEl.dataset.dim = isIncident ? "false" : "true";
    }

    const tagsRow = el("div", "tag-list");
    for (const t of node.tags) {
      tagsRow.appendChild(el("span", "badge", `#${t}`));
    }
    for (const st of node.suggested_tags) {
      if (!node.tags.includes(st)) {
        tagsRow.appendChild(el("span", "badge warn", `+${st}`));
      }
    }

    const inbound = graph.edges.filter((e) => e.target === slug && e.kind === "wikilink");
    const outbound = graph.edges.filter((e) => e.source === slug && e.kind === "wikilink");
    const suggested = graph.edges.filter(
      (e) => (e.source === slug || e.target === slug) && e.kind === "suggested"
    );

    const linksList = el("ul");
    for (const edge of outbound) {
      linksList.appendChild(el("li", null, `-> ${edge.target} (wikilink)`));
    }
    for (const edge of inbound) {
      linksList.appendChild(el("li", null, `<- ${edge.source} (обратная ссылка)`));
    }
    for (const edge of suggested) {
      const peer = edge.source === slug ? edge.target : edge.source;
      linksList.appendChild(el("li", null, `~ ${peer} (рекомендация TF-IDF ${edge.weight})`));
    }
    if (!linksList.children.length) {
      linksList.appendChild(el("li", null, "Связи пока не найдены"));
    }

    const children = [
      el("h3", null, node.label),
      el("p", "subtitle", `${node.rel_path} · ${node.word_count} слов · PageRank ${node.pagerank}`),
      tagsRow,
      el("p", null, node.summary || node.plain_excerpt),
    ];

    if (node.headings && node.headings.length) {
      const headingsList = el("ul", "headings-list");
      for (const heading of node.headings) {
        headingsList.appendChild(el("li", null, heading));
      }
      children.push(el("h4", null, "Разделы заметки"), headingsList);
    }

    children.push(el("h4", null, "Связи заметки"), linksList);

    const matchingCardsCount = flashcards.filter((card) => card.note_slug === slug).length;
    if (matchingCardsCount > 0) {
      const fcBtn = el("button", "primary", `Карточки этой заметки (${matchingCardsCount})`);
      fcBtn.type = "button";
      fcBtn.addEventListener("click", () => {
        setFlashcardFilter(slug);
        switchView("flashcards");
        document.getElementById("view-flashcards")?.focus();
      });
      const actionsRow = el("div", "inspector-actions");
      actionsRow.appendChild(fcBtn);
      children.push(actionsRow);
    }

    clearAndAppend(box, children);
  }

  function renderGraphSvg() {
    const svg = document.getElementById("knowledge-svg");
    if (!svg) return;
    const ns = "http://www.w3.org/2000/svg";
    const nodeById = Object.fromEntries(graph.nodes.map((n) => [n.id, n]));
    const items = [];

    for (const edge of graph.edges) {
      const src = nodeById[edge.source];
      const dst = nodeById[edge.target];
      if (!src || !dst) continue;
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", String(src.x));
      line.setAttribute("y1", String(src.y));
      line.setAttribute("x2", String(dst.x));
      line.setAttribute("y2", String(dst.y));
      line.setAttribute(
        "class",
        edge.kind === "wikilink" ? "graph-edge edge-wikilink" : "graph-edge edge-suggested"
      );
      line.dataset.source = edge.source;
      line.dataset.target = edge.target;
      items.push(line);
    }

    for (const node of graph.nodes) {
      const g = document.createElementNS(ns, "g");
      g.setAttribute("class", "node-group");
      g.setAttribute("tabindex", "0");
      g.setAttribute("role", "button");
      g.setAttribute("aria-label", `Заметка ${node.label}`);
      g.dataset.slug = node.id;
      g.dataset.selected = node.id === selectedSlug ? "true" : "false";

      const radius = 10 + Math.min(12, Math.round(node.pagerank * 85));
      const circle = document.createElementNS(ns, "circle");
      circle.setAttribute("cx", String(node.x));
      circle.setAttribute("cy", String(node.y));
      circle.setAttribute("r", String(radius));
      circle.setAttribute("class", "node-circle");

      const label = document.createElementNS(ns, "text");
      label.setAttribute("x", String(node.x));
      label.setAttribute("y", String(node.y + radius + 14));
      label.setAttribute("class", "node-label");
      label.textContent = node.label.length > 26 ? `${node.label.slice(0, 24)}…` : node.label;

      g.append(circle, label);
      g.addEventListener("click", () => renderInspector(node.id));
      g.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          renderInspector(node.id);
        }
      });
      items.push(g);
    }

    svg.replaceChildren(...items);
  }

  function renderNotesDirectory() {
    const searchInput = document.getElementById("note-search");
    const tagSelect = document.getElementById("tag-filter");
    const listBox = document.getElementById("notes-table-body");
    if (!searchInput || !tagSelect || !listBox) return;

    const allTags = [...new Set(graph.nodes.flatMap((n) => n.tags))].sort();
    for (const tag of allTags) {
      const opt = el("option", null, `#${tag}`);
      opt.value = tag;
      tagSelect.appendChild(opt);
    }

    function updateRows() {
      const q = searchInput.value.trim().toLowerCase();
      const tag = tagSelect.value;
      const filtered = graph.nodes.filter((n) => {
        const matchesTag = !tag || n.tags.includes(tag);
        const hay = `${n.label} ${n.summary} ${n.tags.join(" ")}`.toLowerCase();
        return matchesTag && (!q || hay.includes(q));
      });

      const rows = filtered.map((n) => {
        const tr = el("tr");
        const btn = el("button", null, n.label);
        btn.type = "button";
        btn.addEventListener("click", () => {
          renderInspector(n.id);
          switchView("graph");
        });
        const tdTitle = el("td");
        tdTitle.appendChild(btn);
        tr.append(
          tdTitle,
          el("td", null, n.tags.map((t) => `#${t}`).join(", ") || "—"),
          el("td", null, `${n.in_degree} / ${n.out_degree}`),
          el("td", null, n.summary)
        );
        return tr;
      });
      clearAndAppend(listBox, rows);
      announce(`Найдено заметок: ${filtered.length}`);
    }

    searchInput.addEventListener("input", updateRows);
    tagSelect.addEventListener("change", updateRows);
    updateRows();
  }

  function renderFlashcards() {
    const questionEl = document.getElementById("fc-question");
    const answerEl = document.getElementById("fc-answer");
    const metaEl = document.getElementById("fc-meta");
    const toggleBtn = document.getElementById("fc-toggle");
    const nextBtn = document.getElementById("fc-next");
    const prevBtn = document.getElementById("fc-prev");
    const filterStatusEl = document.getElementById("fc-filter-status");
    const resetFilterBtn = document.getElementById("fc-reset-filter");
    const filterToolbar = document.getElementById("fc-filter-toolbar");
    if (!questionEl || !answerEl || !metaEl || !toggleBtn || !nextBtn || !prevBtn) return;

    function getFilteredCards() {
      if (!activeNoteSlugFilter) return flashcards;
      return flashcards.filter((card) => card.note_slug === activeNoteSlugFilter);
    }

    function draw() {
      const visibleCards = getFilteredCards();
      const isFiltered = activeNoteSlugFilter !== null;
      if (filterToolbar) {
        filterToolbar.hidden = !isFiltered;
      }
      if (filterStatusEl) {
        if (isFiltered) {
          const noteNode = graph.nodes.find((n) => n.id === activeNoteSlugFilter);
          const fallbackTitle = visibleCards[0]?.note_title ?? activeNoteSlugFilter;
          const noteName = noteNode ? noteNode.label : fallbackTitle;
          filterStatusEl.textContent = `Фильтр по заметке: ${noteName} (${visibleCards.length})`;
          filterStatusEl.hidden = false;
        } else {
          filterStatusEl.textContent = "";
          filterStatusEl.hidden = true;
        }
      }
      if (resetFilterBtn) {
        resetFilterBtn.hidden = !isFiltered;
      }

      if (!visibleCards.length) {
        metaEl.textContent = isFiltered ? "По выбранной заметке 0 карточек" : "";
        questionEl.textContent = isFiltered
          ? "Для выбранной заметки карточки повторения отсутствуют."
          : "Карточки повторения отсутствуют.";
        answerEl.textContent = "";
        answerEl.hidden = true;
        toggleBtn.textContent = "Показать ответ";
        toggleBtn.setAttribute("aria-expanded", "false");
        toggleBtn.disabled = true;
        nextBtn.disabled = true;
        prevBtn.disabled = true;
        return;
      }

      if (fcIndex >= visibleCards.length) fcIndex = 0;
      const card = visibleCards[fcIndex];
      metaEl.textContent =
        `Карточка ${fcIndex + 1} из ${visibleCards.length} · ${card.note_title} (${card.source})`;
      questionEl.textContent = card.question;
      answerEl.textContent = card.answer;
      answerEl.hidden = !fcRevealed;
      toggleBtn.disabled = false;
      nextBtn.disabled = false;
      prevBtn.disabled = false;
      toggleBtn.textContent = fcRevealed ? "Скрыть ответ" : "Показать ответ";
      toggleBtn.setAttribute("aria-expanded", String(fcRevealed));
    }

    drawFlashcards = draw;

    toggleBtn.addEventListener("click", () => {
      if (!getFilteredCards().length) return;
      fcRevealed = !fcRevealed;
      draw();
    });
    nextBtn.addEventListener("click", () => {
      const visibleCards = getFilteredCards();
      if (!visibleCards.length) return;
      fcIndex = (fcIndex + 1) % visibleCards.length;
      fcRevealed = false;
      draw();
    });
    prevBtn.addEventListener("click", () => {
      const visibleCards = getFilteredCards();
      if (!visibleCards.length) return;
      fcIndex = (fcIndex - 1 + visibleCards.length) % visibleCards.length;
      fcRevealed = false;
      draw();
    });
    if (resetFilterBtn) {
      resetFilterBtn.addEventListener("click", () => {
        setFlashcardFilter(null);
        toggleBtn.focus();
      });
    }
    draw();
  }

  function renderAudit() {
    const summaryEl = document.getElementById("audit-synthesis");
    const issuesEl = document.getElementById("audit-issues-body");
    if (summaryEl) {
      summaryEl.textContent = manifest.vault_synthesis || "Синтез отсутствует.";
    }
    if (!issuesEl) return;

    if (!audit.issues.length) {
      const tr = el("tr");
      const td = el("td", null, "Замечания отсутствуют — база знаний прошла строгий аудит.");
      td.colSpan = 4;
      tr.appendChild(td);
      clearAndAppend(issuesEl, [tr]);
      return;
    }

    const rows = audit.issues.map((issue) => {
      const tr = el("tr");
      const badgeCls =
        issue.severity === "error" ? "err" : issue.severity === "warning" ? "warn" : "";
      const sevTd = el("td");
      sevTd.appendChild(el("span", `badge ${badgeCls}`, issue.severity.toUpperCase()));
      tr.append(
        sevTd,
        el("td", null, issue.code),
        el("td", null, issue.note_path),
        el("td", null, issue.message)
      );
      return tr;
    });
    clearAndAppend(issuesEl, rows);
  }

  renderGraphSvg();
  if (selectedSlug) renderInspector(selectedSlug);
  renderNotesDirectory();
  renderFlashcards();
  renderAudit();
})();
"""


def _safe_inline_json(payload: object) -> str:
    """Сериализует JSON для встроенного блока <script type='application/json'> без XSS."""
    return json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")


def build_portal_site(
    out_site_dir: Path,
    *,
    graph: VaultGraph,
    audit: AuditReport,
    flashcards: list[Flashcard],
    manifest: BuildManifest,
) -> Path:
    """Записывает статический портал (index.html, styles.css, app.js) в каталог out_site_dir."""
    out_site_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "graph": graph.model_dump(mode="json"),
        "audit": audit.model_dump(mode="json"),
        "flashcards": [card.model_dump(mode="json") for card in flashcards],
        "manifest": manifest.model_dump(mode="json"),
    }
    status_class = "ok" if audit.passed else "err"
    status_label = "PASS" if audit.passed else "FAIL"

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <script>
    try {{
      const savedTheme = localStorage.getItem("color-scheme") ?? "light dark";
      document.querySelector('meta[name="color-scheme"]').content = savedTheme;
    }} catch (e) {{}}
  </script>
  <title>VaultForge — Портал базы знаний</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <a href="#main-content" class="skip-link visually-hidden">Перейти к содержимому</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <div class="brand">
        <svg aria-hidden="true" width="28" height="28" viewBox="0 0 24 24"
             fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="6" cy="6" r="3"></circle>
          <circle cx="18" cy="6" r="3"></circle>
          <circle cx="12" cy="18" r="3"></circle>
          <path d="M8.5 7.5 11 15M15.5 7.5 13 15M9 6h6"></path>
        </svg>
        <div>
          <h1>VaultForge Knowledge Portal</h1>
          <p class="subtitle">Режим ИИ: {manifest.ai_mode} · {manifest.ai_provider_summary}</p>
        </div>
      </div>
      <div class="controls">
        <nav aria-label="Разделы портала" class="nav-tabs">
          <button type="button" data-view-btn="graph" aria-pressed="true">Граф знаний</button>
          <button type="button" data-view-btn="notes" aria-pressed="false">
            Заметки ({audit.total_notes})
          </button>
          <button type="button" data-view-btn="flashcards" aria-pressed="false">
            Карточки ({len(flashcards)})
          </button>
          <button type="button" data-view-btn="audit" aria-pressed="false">Аудит и синтез</button>
        </nav>
        <button type="button" id="theme-toggle" aria-label="Переключить цветовую тему">
          <span class="theme-icon-light">Светлая тема</span>
          <span class="theme-icon-dark">Тёмная тема</span>
        </button>
      </div>
    </div>
  </header>

  <main id="main-content" tabindex="-1" class="container">
    <div id="live-status" class="visually-hidden" aria-live="polite"></div>
    <section aria-label="Сводные метрики">
      <div class="metrics-grid">
        <div class="card">
          <div class="metric-label">Health Score</div>
          <div class="metric-value">
            {audit.health_score}/100 <span class="badge {status_class}">{status_label}</span>
          </div>
        </div>
        <div class="card">
          <div class="metric-label">Заметки / Wikilinks</div>
          <div class="metric-value">{audit.total_notes} / {audit.total_links}</div>
        </div>
        <div class="card">
          <div class="metric-label">Битые ссылки / Сироты</div>
          <div class="metric-value">{audit.broken_links} / {audit.orphan_notes}</div>
        </div>
        <div class="card">
          <div class="metric-label">Кэш Hits / Live Calls</div>
          <div class="metric-value">{manifest.cache_hits} / {manifest.live_calls}</div>
        </div>
      </div>
    </section>

    <section id="view-graph">
      <h2>Карта связей базы знаний</h2>
      <p class="subtitle">
        Сплошные линии — явные <code>[[wikilinks]]</code>; пунктир — скрытые связи по TF-IDF.
        Доступный табличный вид находится на вкладке «Заметки».
      </p>
      <div class="workspace-grid">
        <div class="card">
          <div class="graph-box">
            <svg id="knowledge-svg" class="graph-svg" viewBox="0 0 800 520"
                 role="img" aria-label="Интерактивный граф заметок">
              <title>Граф заметок VaultForge</title>
            </svg>
          </div>
          <div class="graph-legend" role="group" aria-label="Легенда графа">
            <span class="legend-chip">
              <svg aria-hidden="true" class="legend-icon"
                   width="28" height="12" viewBox="0 0 28 12">
                <line x1="2" y1="6" x2="26" y2="6" class="edge-wikilink"></line>
              </svg>
              <span>[[wikilink]]</span>
            </span>
            <span class="legend-chip">
              <svg aria-hidden="true" class="legend-icon"
                   width="28" height="12" viewBox="0 0 28 12">
                <line x1="2" y1="6" x2="26" y2="6" class="edge-suggested"></line>
              </svg>
              <span>TF-IDF рекомендация</span>
            </span>
            <span class="legend-chip">
              <svg aria-hidden="true" class="legend-icon"
                   width="26" height="16" viewBox="0 0 26 16">
                <circle cx="6" cy="9" r="3" class="node-circle"></circle>
                <circle cx="17" cy="8" r="6" class="node-circle"></circle>
              </svg>
              <span>PageRank</span>
            </span>
          </div>
        </div>
        <aside id="node-inspector" class="card" aria-label="Инспектор выбранной заметки"></aside>
      </div>
    </section>

    <section id="view-notes" hidden>
      <h2>Каталог заметок и таблица смежности</h2>
      <div class="toolbar">
        <div class="field">
          <label for="note-search">Поиск по заголовку, саммари и тегам</label>
          <input id="note-search" type="search" placeholder="Например: gigachat, ci, graph...">
        </div>
        <div class="field">
          <label for="tag-filter">Фильтр по тегу</label>
          <select id="tag-filter">
            <option value="">Все теги</option>
          </select>
        </div>
      </div>
      <div class="card table-wrap">
        <table>
          <caption>Список заметок базы знаний (доступная альтернатива графу)</caption>
          <thead>
            <tr>
              <th scope="col">Заметка</th>
              <th scope="col">Теги</th>
              <th scope="col">Связи (вх/исх)</th>
              <th scope="col">Краткое саммари</th>
            </tr>
          </thead>
          <tbody id="notes-table-body"></tbody>
        </table>
      </div>
    </section>

    <section id="view-flashcards" tabindex="-1" hidden>
      <h2>Тренажёр активного повторения</h2>
      <div class="card flashcard-stage">
        <div id="fc-filter-toolbar" class="flashcard-toolbar" hidden>
          <span id="fc-filter-status" class="badge" hidden></span>
          <button type="button" id="fc-reset-filter" hidden>Показать все карточки</button>
        </div>
        <p id="fc-meta" class="subtitle"></p>
        <div class="flashcard-body">
          <h3 id="fc-question"></h3>
          <p id="fc-answer" hidden></p>
        </div>
        <div class="controls">
          <button type="button" id="fc-prev">Назад</button>
          <button type="button" id="fc-toggle" class="primary" aria-expanded="false">
            Показать ответ
          </button>
          <button type="button" id="fc-next">Далее</button>
        </div>
      </div>
    </section>

    <section id="view-audit" hidden>
      <h2>Аудит целостности и синтез базы знаний</h2>
      <div class="card" style="margin-bottom: 16px;">
        <h3>Синтез</h3>
        <p id="audit-synthesis"></p>
      </div>
      <div class="card table-wrap">
        <table>
          <caption>Замечания аудита качества заметок</caption>
          <thead>
            <tr>
              <th scope="col">Уровень</th>
              <th scope="col">Код</th>
              <th scope="col">Файл</th>
              <th scope="col">Описание</th>
            </tr>
          </thead>
          <tbody id="audit-issues-body"></tbody>
        </table>
      </div>
    </section>
  </main>

  <footer class="container">
    <p class="subtitle">Собрано VaultForge · {manifest.generated_at}</p>
  </footer>

  <script id="vaultforge-data" type="application/json">{_safe_inline_json(bundle)}</script>
  <script src="app.js"></script>
</body>
</html>
"""

    index_path = out_site_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")
    (out_site_dir / "styles.css").write_text(_STYLES_CSS, encoding="utf-8")
    (out_site_dir / "app.js").write_text(_APP_JS, encoding="utf-8")
    return index_path
