"""Генератор статического доступного веб-портала базы знаний VaultForge."""

from __future__ import annotations

import json
from pathlib import Path

from vaultforge.models import AuditReport, BuildManifest, Flashcard, VaultGraph

_STYLES_CSS = """\
:root {
  --bg-light: #f4f6fb;
  --bg-dark: #070b14;
  --surface-light: #ffffff;
  --surface-dark: #0f1729;
  --surface-elev-light: #f8fafc;
  --surface-elev-dark: #152038;
  --muted-light: #e8eef6;
  --muted-dark: #1b2845;
  --text-light: #0f172a;
  --text-dark: #f1f5f9;
  --text-sub-light: #475569;
  --text-sub-dark: #94a3b8;
  --border-light: #d7e0ec;
  --border-dark: #24324d;
  --accent-light: #2563eb;
  --accent-dark: #60a5fa;
  --accent-soft-light: rgb(37 99 235 / 0.10);
  --accent-soft-dark: rgb(96 165 250 / 0.16);
  --on-accent-light: #ffffff;
  --on-accent-dark: #061224;
  --ok-light: #15803d;
  --ok-dark: #4ade80;
  --ok-soft-light: rgb(21 128 61 / 0.12);
  --ok-soft-dark: rgb(74 222 128 / 0.14);
  --warn-light: #b45309;
  --warn-dark: #fbbf24;
  --warn-soft-light: rgb(217 119 6 / 0.14);
  --warn-soft-dark: rgb(251 191 36 / 0.16);
  --err-light: #dc2626;
  --err-dark: #f87171;
  --err-soft-light: rgb(220 38 38 / 0.12);
  --err-soft-dark: rgb(248 113 113 / 0.16);
  --grid-dot-light: rgb(100 116 139 / 0.22);
  --grid-dot-dark: rgb(148 163 184 / 0.16);
  --scrollbar-track-light: #eef2f7;
  --scrollbar-track-dark: #0f1729;
  --scrollbar-thumb-light: #94a3b8;
  --scrollbar-thumb-dark: #475569;

  --bg: var(--bg-light);
  --surface: var(--surface-light);
  --surface-elev: var(--surface-elev-light);
  --muted: var(--muted-light);
  --text: var(--text-light);
  --text-sub: var(--text-sub-light);
  --border: var(--border-light);
  --accent: var(--accent-light);
  --accent-soft: var(--accent-soft-light);
  --on-accent: var(--on-accent-light);
  --ok: var(--ok-light);
  --ok-soft: var(--ok-soft-light);
  --warn: var(--warn-light);
  --warn-soft: var(--warn-soft-light);
  --err: var(--err-light);
  --err-soft: var(--err-soft-light);
  --grid-dot: var(--grid-dot-light);
  --scrollbar-track: var(--scrollbar-track-light);
  --scrollbar-thumb: var(--scrollbar-thumb-light);
  --radius: 12px;
  --shadow: 0 1px 3px rgb(15 23 42 / 0.08), 0 8px 24px rgb(15 23 42 / 0.04);
  color-scheme: light dark;
  scrollbar-color: var(--scrollbar-thumb) var(--scrollbar-track);
}

@media (prefers-color-scheme: dark) {
  :root {
    --bg: var(--bg-dark);
    --surface: var(--surface-dark);
    --surface-elev: var(--surface-elev-dark);
    --muted: var(--muted-dark);
    --text: var(--text-dark);
    --text-sub: var(--text-sub-dark);
    --border: var(--border-dark);
    --accent: var(--accent-dark);
    --accent-soft: var(--accent-soft-dark);
    --on-accent: var(--on-accent-dark);
    --ok: var(--ok-dark);
    --ok-soft: var(--ok-soft-dark);
    --warn: var(--warn-dark);
    --warn-soft: var(--warn-soft-dark);
    --err: var(--err-dark);
    --err-soft: var(--err-soft-dark);
    --grid-dot: var(--grid-dot-dark);
    --scrollbar-track: var(--scrollbar-track-dark);
    --scrollbar-thumb: var(--scrollbar-thumb-dark);
  }
}

@supports (color: light-dark(white, black)) {
  :root {
    --bg: light-dark(var(--bg-light), var(--bg-dark));
    --surface: light-dark(var(--surface-light), var(--surface-dark));
    --surface-elev: light-dark(var(--surface-elev-light), var(--surface-elev-dark));
    --muted: light-dark(var(--muted-light), var(--muted-dark));
    --text: light-dark(var(--text-light), var(--text-dark));
    --text-sub: light-dark(var(--text-sub-light), var(--text-sub-dark));
    --border: light-dark(var(--border-light), var(--border-dark));
    --accent: light-dark(var(--accent-light), var(--accent-dark));
    --accent-soft: light-dark(var(--accent-soft-light), var(--accent-soft-dark));
    --on-accent: light-dark(var(--on-accent-light), var(--on-accent-dark));
    --ok: light-dark(var(--ok-light), var(--ok-dark));
    --ok-soft: light-dark(var(--ok-soft-light), var(--ok-soft-dark));
    --warn: light-dark(var(--warn-light), var(--warn-dark));
    --warn-soft: light-dark(var(--warn-soft-light), var(--warn-soft-dark));
    --err: light-dark(var(--err-light), var(--err-dark));
    --err-soft: light-dark(var(--err-soft-light), var(--err-soft-dark));
    --grid-dot: light-dark(var(--grid-dot-light), var(--grid-dot-dark));
    --scrollbar-track: light-dark(var(--scrollbar-track-light), var(--scrollbar-track-dark));
    --scrollbar-thumb: light-dark(var(--scrollbar-thumb-light), var(--scrollbar-thumb-dark));
  }
}

@supports not (scrollbar-color: auto) {
  ::-webkit-scrollbar {
    width: 12px;
    height: 12px;
  }

  ::-webkit-scrollbar-thumb {
    background: var(--scrollbar-thumb);
  }

  ::-webkit-scrollbar-track {
    background: var(--scrollbar-track);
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
  font-family: "IBM Plex Sans", "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
  background-color: var(--bg);
  background-image: radial-gradient(
    ellipse 80% 35% at 50% -10%,
    var(--accent-soft),
    transparent 70%
  );
  background-repeat: no-repeat;
  color: var(--text);
  line-height: 1.55;
  min-height: 100vh;
}

code, pre, .mono {
  font-family: "JetBrains Mono", "Fira Code", ui-monospace, monospace;
}

h1, h2, h3, h4 {
  text-wrap: balance;
}

.inspector-summary,
.synthesis-text,
.flashcard-question,
.flashcard-answer {
  text-wrap: pretty;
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
  max-width: 1260px;
  margin: 0 auto;
  padding: 20px;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  border-bottom: 1px solid var(--border);
  background: color-mix(in srgb, var(--surface) 88%, transparent);
  backdrop-filter: blur(12px);
}

.topbar .container {
  padding-top: 14px;
  padding-bottom: 14px;
}

.topbar-inner {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  justify-content: space-between;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  flex-shrink: 0;
  border-radius: 10px;
  background: var(--accent-soft);
  border: 1px solid var(--border);
  color: var(--accent);
}

.brand h1 {
  margin: 0;
  font-size: 1.2rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.subtitle {
  margin: 0;
  font-size: 0.875rem;
  color: var(--text-sub);
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 16px;
  margin-bottom: 12px;
}

.section-head h2 {
  margin: 0;
  font-size: 1.25rem;
  letter-spacing: -0.01em;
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
  gap: 4px;
  padding: 4px;
  border-radius: 12px;
  background: var(--bg);
  border: 1px solid var(--border);
}

button {
  min-block-size: 38px;
  padding: 8px 14px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
  color: var(--text);
  font: inherit;
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.16s ease, border-color 0.16s ease, color 0.16s ease;
}

.nav-tabs button {
  border-color: transparent;
  background: transparent;
  min-block-size: 40px;
  padding: 6px 12px;
  border-radius: 8px;
}

.nav-tabs button:hover {
  background: var(--muted);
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

button[aria-pressed="true"]:hover,
button.primary:hover {
  background: color-mix(in srgb, var(--accent) 88%, var(--text));
  border-color: color-mix(in srgb, var(--accent) 88%, var(--text));
}

.theme-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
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
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px;
  margin: 4px 0 22px;
}

.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px;
  box-shadow: var(--shadow);
}

.metric-card {
  padding: 16px 18px;
  transition: border-color 0.16s ease;
}

.metric-card:hover {
  border-color: var(--accent);
}

.metric-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.metric-icon {
  color: var(--text-sub);
  flex-shrink: 0;
}

.metric-label {
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--text-sub);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.metric-value {
  margin-top: 8px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 1.55rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 0.76rem;
  font-weight: 600;
  border: 1px solid var(--border);
  background: var(--muted);
  color: var(--text);
}

.badge.ok {
  color: var(--ok);
  background: var(--ok-soft);
  border-color: color-mix(in srgb, var(--ok) 35%, transparent);
}

.badge.warn {
  color: var(--warn);
  background: var(--warn-soft);
  border-color: color-mix(in srgb, var(--warn) 35%, transparent);
}

.badge.err {
  color: var(--err);
  background: var(--err-soft);
  border-color: color-mix(in srgb, var(--err) 35%, transparent);
}

.workspace-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(320px, 1fr);
  gap: 16px;
  align-items: start;
}

.graph-box {
  width: 100%;
  overflow: auto;
  border-radius: 10px;
  border: 1px solid var(--border);
  background-color: var(--bg);
  background-image: radial-gradient(var(--grid-dot) 1px, transparent 1px);
  background-size: 20px 20px;
}

.graph-svg {
  display: block;
  width: 100%;
  height: auto;
  aspect-ratio: 800 / 520;
  min-height: 410px;
}

.graph-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  align-items: center;
  margin-top: 12px;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface-elev);
  font-size: 0.84rem;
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
  stroke-opacity: 0.52;
  stroke-width: 1.8;
}

.edge-suggested {
  stroke: var(--warn);
  stroke-opacity: 0.78;
  stroke-width: 1.7;
  stroke-dasharray: 5 4;
}

.graph-edge.edge-wikilink[data-active="true"] {
  stroke: var(--accent);
  stroke-opacity: 0.96;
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
  filter: drop-shadow(0 0 8px var(--accent-soft));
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
  opacity: 0.9;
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
  paint-order: stroke;
  stroke: var(--bg);
  stroke-width: 4px;
  stroke-linejoin: round;
  transition: opacity 0.16s ease;
}

.node-label[data-selected="true"] {
  font-weight: 700;
}

.node-label[data-dim="true"] {
  opacity: 0.28;
}

.inspector-panel {
  min-height: 620px;
}

.inspector-panel h3 {
  margin: 0 0 6px;
  font-size: 1.1rem;
  line-height: 1.35;
}

.inspector-panel h4 {
  margin: 14px 0 6px;
  font-size: 0.85rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-sub);
}

.inspector-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-bottom: 8px;
}

.inspector-summary {
  margin: 10px 0 12px;
  padding: 10px 12px;
  border-left: 3px solid var(--accent);
  border-radius: 0 8px 8px 0;
  background: var(--surface-elev);
  font-size: 0.93rem;
}

.headings-list,
.links-list {
  margin: 4px 0 10px;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.links-list {
  list-style: none;
  padding-left: 0;
}

.link-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-block-size: 38px;
  padding: 6px 10px;
  border-radius: 7px;
  border: 1px solid var(--border);
  background: var(--surface-elev);
  color: var(--text);
  font-size: 0.83rem;
  text-align: left;
}

.link-pill:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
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
  gap: 12px;
  margin-bottom: 14px;
  align-items: end;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  flex: 1;
  min-width: 210px;
}

.field label {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--text-sub);
}

input[type="search"], select {
  min-block-size: 40px;
  padding: 7px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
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
  max-width: 720px;
  margin: 0 auto;
}

.flashcard-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.fc-progress-track {
  width: 100%;
  height: 6px;
  margin: 8px 0 14px;
  border-radius: 999px;
  background: var(--muted);
  overflow: hidden;
}

.fc-progress-fill {
  height: 100%;
  width: 0%;
  border-radius: 999px;
  background: var(--accent);
  transition: width 0.2s ease;
}

.flashcard-body {
  min-height: 190px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 14px;
  padding: 8px 0;
}

.flashcard-question {
  margin: 0;
  font-size: 1.15rem;
  line-height: 1.45;
}

.flashcard-answer {
  margin: 0;
  padding: 12px 14px;
  border-left: 3px solid var(--ok);
  border-radius: 0 8px 8px 0;
  background: var(--ok-soft);
  font-size: 0.96rem;
}

.kbd-hint {
  margin-top: 12px;
  font-size: 0.8rem;
  color: var(--text-sub);
}

.synthesis-card {
  margin-bottom: 16px;
  border-top: 3px solid var(--accent);
}

.synthesis-text {
  max-width: 74ch;
  margin: 8px 0 0;
  white-space: pre-line;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.91rem;
}

th, td {
  padding: 11px 12px;
  border-bottom: 1px solid var(--border);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--text-sub);
  font-weight: 600;
  font-size: 0.82rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

tbody tr:hover {
  background: var(--surface-elev);
}

td.num-cell {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.site-footer {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
}

@media (max-width: 960px) {
  .workspace-grid {
    grid-template-columns: 1fr;
  }

  .inspector-panel {
    min-height: 320px;
  }
}

@media (pointer: coarse) {
  button,
  .nav-tabs button,
  .link-pill {
    min-block-size: 44px;
  }
}

@media (max-width: 640px) {
  .container {
    padding: 14px;
  }

  .card {
    padding: 14px;
  }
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
  const nodeLabelBySlug = Object.fromEntries(graph.nodes.map((n) => [n.id, n.label]));

  function setFlashcardFilter(slug) {
    activeNoteSlugFilter = slug || null;
    fcIndex = 0;
    fcRevealed = false;
    drawFlashcards();
    if (activeNoteSlugFilter) {
      const label = nodeLabelBySlug[activeNoteSlugFilter] ?? activeNoteSlugFilter;
      announce(`Фильтр карточек: ${label}`);
    } else {
      announce("Фильтр карточек сброшен: показаны все карточки");
    }
  }

  function makeLinkItem(prefix, targetSlug, suffix) {
    const li = el("li");
    const targetTitle = nodeLabelBySlug[targetSlug] ?? targetSlug;
    const btn = el("button", "link-pill", `${prefix} ${targetTitle} · ${suffix}`);
    btn.type = "button";
    btn.addEventListener("click", () => renderInspector(targetSlug));
    li.appendChild(btn);
    return li;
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

    for (const group of document.querySelectorAll(".node-group, .node-label")) {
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

    const metaRow = el("div", "inspector-meta");
    metaRow.append(
      el("span", "badge mono", node.rel_path),
      el("span", "badge", `${node.word_count} слов`),
      el("span", "badge", `PR ${node.pagerank}`)
    );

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

    const linksList = el("ul", "links-list");
    for (const edge of outbound) {
      linksList.appendChild(makeLinkItem("->", edge.target, "wikilink"));
    }
    for (const edge of inbound) {
      linksList.appendChild(makeLinkItem("<-", edge.source, "обратная"));
    }
    for (const edge of suggested) {
      const peer = edge.source === slug ? edge.target : edge.source;
      linksList.appendChild(makeLinkItem("~", peer, `TF-IDF ${edge.weight}`));
    }
    if (!linksList.children.length) {
      linksList.appendChild(el("li", "subtitle", "Связи пока не найдены"));
    }

    const children = [
      el("h3", null, node.label),
      metaRow,
      tagsRow,
      el("p", "inspector-summary", node.summary || node.plain_excerpt),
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
    const labelItems = [];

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

      g.append(circle);
      g.addEventListener("click", () => renderInspector(node.id));
      g.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          renderInspector(node.id);
        }
      });
      items.push(g);

      const label = document.createElementNS(ns, "text");
      label.setAttribute("x", String(node.x));
      label.setAttribute("y", String(node.y + radius + 15));
      label.setAttribute("class", "node-label");
      label.setAttribute("aria-hidden", "true");
      label.dataset.slug = node.id;
      label.dataset.selected = node.id === selectedSlug ? "true" : "false";
      label.textContent = node.label.length > 26 ? `${node.label.slice(0, 24)}…` : node.label;
      labelItems.push(label);
    }

    svg.replaceChildren(...items, ...labelItems);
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

    function updateRows(shouldAnnounce = true) {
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
          el("td", "num-cell", `${n.in_degree} / ${n.out_degree}`),
          el("td", null, n.summary)
        );
        return tr;
      });
      clearAndAppend(listBox, rows);
      if (shouldAnnounce) announce(`Найдено заметок: ${filtered.length}`);
    }

    searchInput.addEventListener("input", () => updateRows(true));
    tagSelect.addEventListener("change", () => updateRows(true));
    updateRows(false);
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
    const progressEl = document.getElementById("fc-progress");
    const progressFillEl = document.getElementById("fc-progress-fill");
    if (!questionEl || !answerEl || !metaEl || !toggleBtn || !nextBtn || !prevBtn) return;

    function getFilteredCards() {
      if (!activeNoteSlugFilter) return flashcards;
      return flashcards.filter((card) => card.note_slug === activeNoteSlugFilter);
    }

    function updateProgress(visibleCount) {
      const pct = visibleCount ? Math.round(((fcIndex + 1) / visibleCount) * 100) : 0;
      if (progressFillEl) progressFillEl.style.width = `${pct}%`;
      if (progressEl) progressEl.setAttribute("aria-valuenow", String(pct));
    }

    function draw() {
      const visibleCards = getFilteredCards();
      const isFiltered = activeNoteSlugFilter !== null;
      if (filterToolbar) {
        filterToolbar.hidden = !isFiltered;
      }
      if (filterStatusEl) {
        if (isFiltered) {
          const fallbackTitle = visibleCards[0]?.note_title ?? activeNoteSlugFilter;
          const noteName = nodeLabelBySlug[activeNoteSlugFilter] ?? fallbackTitle;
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
        updateProgress(0);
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
      updateProgress(visibleCards.length);
    }

    function stepCard(delta) {
      const visibleCards = getFilteredCards();
      if (!visibleCards.length) return;
      fcIndex = (fcIndex + delta + visibleCards.length) % visibleCards.length;
      fcRevealed = false;
      draw();
    }

    drawFlashcards = draw;

    toggleBtn.addEventListener("click", () => {
      if (!getFilteredCards().length) return;
      fcRevealed = !fcRevealed;
      draw();
    });
    nextBtn.addEventListener("click", () => stepCard(1));
    prevBtn.addEventListener("click", () => stepCard(-1));
    if (resetFilterBtn) {
      resetFilterBtn.addEventListener("click", () => {
        setFlashcardFilter(null);
        toggleBtn.focus();
      });
    }
    document.addEventListener("keydown", (ev) => {
      const panel = document.getElementById("view-flashcards");
      if (!panel || panel.hidden) return;
      const tagName = document.activeElement?.tagName;
      if (tagName === "INPUT" || tagName === "SELECT" || tagName === "TEXTAREA") return;
      if (ev.key === "ArrowRight") {
        stepCard(1);
      } else if (ev.key === "ArrowLeft") {
        stepCard(-1);
      } else if (ev.key === " " && tagName !== "BUTTON" && getFilteredCards().length) {
        ev.preventDefault();
        fcRevealed = !fcRevealed;
        draw();
      }
    });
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
        el("td", "mono", issue.code),
        el("td", "mono", issue.note_path),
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
    fonts_url = (
        "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700"
        "&family=JetBrains+Mono:wght@400;500;600&display=swap"
    )
    favicon_url = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
        "fill='none' stroke='%232563eb' stroke-width='2'%3E%3Ccircle cx='6' cy='6' r='3'/%3E"
        "%3Ccircle cx='18' cy='6' r='3'/%3E%3Ccircle cx='12' cy='18' r='3'/%3E"
        "%3Cpath d='M8.5 7.5 11 15M15.5 7.5 13 15M9 6h6'/%3E%3C/svg%3E"
    )
    meta_desc = (
        "VaultForge — интерактивный портал базы знаний: граф связей, "
        "TF-IDF рекомендации, аудит Markdown и карточки повторения GigaChat-Pro/Max."
    )

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{meta_desc}">
  <meta name="color-scheme" content="light dark">
  <script>
    try {{
      const savedTheme = localStorage.getItem("color-scheme") ?? "light dark";
      document.querySelector('meta[name="color-scheme"]').content = savedTheme;
    }} catch (e) {{}}
  </script>
  <title>VaultForge — Портал базы знаний</title>
  <link rel="icon" type="image/svg+xml" href="{favicon_url}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{fonts_url}">
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <a href="#main-content" class="skip-link visually-hidden">Перейти к содержимому</a>
  <header class="topbar">
    <div class="container topbar-inner">
      <div class="brand">
        <div class="brand-mark">
          <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24"
               fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="6" cy="6" r="3"></circle>
            <circle cx="18" cy="6" r="3"></circle>
            <circle cx="12" cy="18" r="3"></circle>
            <path d="M8.5 7.5 11 15M15.5 7.5 13 15M9 6h6"></path>
          </svg>
        </div>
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
        <button type="button" id="theme-toggle" class="theme-toggle-btn">
          <span class="theme-icon-light">
            <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24"
                 fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="4"></circle>
              <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2"></path>
              <path d="M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"></path>
            </svg>
            <span>Светлая тема</span>
          </span>
          <span class="theme-icon-dark">
            <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24"
                 fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
            </svg>
            <span>Тёмная тема</span>
          </span>
        </button>
      </div>
    </div>
  </header>

  <main id="main-content" tabindex="-1" class="container">
    <div id="live-status" class="visually-hidden" aria-live="polite"></div>
    <section aria-label="Сводные метрики">
      <div class="metrics-grid">
        <div class="card metric-card">
          <div class="metric-head">
            <span class="metric-label">Health Score</span>
            <svg aria-hidden="true" class="metric-icon" width="18" height="18" viewBox="0 0 24 24"
                 fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
              <path d="m9 12 2 2 4-4"></path>
            </svg>
          </div>
          <div class="metric-value">
            <span>{audit.health_score}/100</span>
            <span class="badge {status_class}">{status_label}</span>
          </div>
        </div>
        <div class="card metric-card">
          <div class="metric-head">
            <span class="metric-label">Заметки / Wikilinks</span>
            <svg aria-hidden="true" class="metric-icon" width="18" height="18" viewBox="0 0 24 24"
                 fill="none" stroke="currentColor" stroke-width="2">
              <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
              <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
            </svg>
          </div>
          <div class="metric-value">{audit.total_notes} / {audit.total_links}</div>
        </div>
        <div class="card metric-card">
          <div class="metric-head">
            <span class="metric-label">Битые ссылки / Сироты</span>
            <svg aria-hidden="true" class="metric-icon" width="18" height="18" viewBox="0 0 24 24"
                 fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"></circle>
              <path d="M12 8v4M12 16h.01"></path>
            </svg>
          </div>
          <div class="metric-value">{audit.broken_links} / {audit.orphan_notes}</div>
        </div>
        <div class="card metric-card">
          <div class="metric-head">
            <span class="metric-label">Кэш Hits / Live Calls</span>
            <svg aria-hidden="true" class="metric-icon" width="18" height="18" viewBox="0 0 24 24"
                 fill="none" stroke="currentColor" stroke-width="2">
              <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"></path>
            </svg>
          </div>
          <div class="metric-value">{manifest.cache_hits} / {manifest.live_calls}</div>
        </div>
      </div>
    </section>

    <section id="view-graph">
      <div class="section-head">
        <h2>Карта связей базы знаний</h2>
        <p class="subtitle">
          Кликните по узлу, чтобы подсветить соседей и перейти по связям.
        </p>
      </div>
      <div class="workspace-grid">
        <div class="card">
          <div class="graph-box">
            <svg id="knowledge-svg" class="graph-svg" viewBox="0 0 800 520"
                 role="group" aria-label="Интерактивный граф заметок">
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
        <aside id="node-inspector" class="card inspector-panel"
               aria-label="Инспектор выбранной заметки"></aside>
      </div>
    </section>

    <section id="view-notes" hidden>
      <div class="section-head">
        <h2>Каталог заметок и таблица смежности</h2>
        <p class="subtitle">Доступный табличный вид с живым фильтром по тексту и тегам.</p>
      </div>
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
      <div class="section-head">
        <h2>Тренажёр активного повторения</h2>
        <p class="subtitle">Карточки вопрос-ответ для проверки понимания базы знаний.</p>
      </div>
      <div class="card flashcard-stage">
        <div id="fc-filter-toolbar" class="flashcard-toolbar" hidden>
          <span id="fc-filter-status" class="badge" hidden></span>
          <button type="button" id="fc-reset-filter" hidden>Показать все карточки</button>
        </div>
        <p id="fc-meta" class="subtitle"></p>
        <div id="fc-progress" class="fc-progress-track" role="progressbar"
             aria-label="Прогресс по карточкам" aria-valuemin="0" aria-valuemax="100"
             aria-valuenow="0">
          <div id="fc-progress-fill" class="fc-progress-fill"></div>
        </div>
        <div class="flashcard-body">
          <h3 id="fc-question" class="flashcard-question"></h3>
          <p id="fc-answer" class="flashcard-answer" hidden></p>
        </div>
        <div class="controls">
          <button type="button" id="fc-prev">Назад</button>
          <button type="button" id="fc-toggle" class="primary" aria-expanded="false">
            Показать ответ
          </button>
          <button type="button" id="fc-next">Далее</button>
        </div>
        <p class="kbd-hint">Горячие клавиши: ← / → переключение карточек, Пробел — ответ.</p>
      </div>
    </section>

    <section id="view-audit" hidden>
      <div class="section-head">
        <h2>Аудит целостности и синтез базы знаний</h2>
        <p class="subtitle">Сквозной обзор структуры и контроль качества Markdown.</p>
      </div>
      <div class="card synthesis-card">
        <div class="section-head" style="margin-bottom: 4px;">
          <h3 style="margin: 0;">Синтез базы знаний</h3>
          <span class="badge">GigaChat-Max</span>
        </div>
        <p id="audit-synthesis" class="synthesis-text"></p>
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

  <footer class="container site-footer">
    <p class="subtitle">VaultForge Knowledge Portal · {manifest.generated_at}</p>
    <p class="subtitle mono">ai_mode={manifest.ai_mode} · health={audit.health_score}/100</p>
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
