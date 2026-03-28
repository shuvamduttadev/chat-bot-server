/**
 * index.jsx — Widget entry point + styles
 *
 * Changes vs previous version:
 *  - Added CSS for the new in-chat attachment bubble (.aisw-bubble--attachments,
 *    .aisw-attachment-bubble, .aisw-attach-chip, .aisw-attach-img,
 *    .aisw-attach-icon, .aisw-attach-info, .aisw-attach-name, .aisw-attach-size)
 *  - All other styles are unchanged.
 */

import React from "react";
import { createRoot } from "react-dom/client";
import Widget from "./Widget.jsx";

// ─────────────────────────────────────────────────────────────────────────────
// Defaults
// ─────────────────────────────────────────────────────────────────────────────

const DEFAULTS = {
  appId:          "",
  endpoint:       "http://localhost:8000",
  uploadEndpoint: "http://localhost:8000/api/upload",
  position:       "bottom-right",
  title:          "Vicky S",
  subtitle:       "Support Specialist",
  greeting:       "Hello! How can I help you today?",
  colors: {
    primary:     "#B86B4B",
    primaryDark: "#8F4E36",
    accent:      "#FCE8DE",
    surface:     "#FFFFFF",
    surfaceAlt:  "#FFF6F0",
    border:      "#E6C9BC",
    text:        "#3B2F2A",
    muted:       "#7A6C65",
  },
};

// ─────────────────────────────────────────────────────────────────────────────
// Deep merge (plain objects only, not arrays)
// ─────────────────────────────────────────────────────────────────────────────

function merge(target, source) {
  const out = { ...target };
  Object.keys(source || {}).forEach((key) => {
    if (source[key] && typeof source[key] === "object" && !Array.isArray(source[key])) {
      out[key] = merge(target[key] || {}, source[key]);
    } else {
      out[key] = source[key];
    }
  });
  return out;
}

// ─────────────────────────────────────────────────────────────────────────────
// Widget position styles (injected on the host element)
// ─────────────────────────────────────────────────────────────────────────────

function positionStyles(pos) {
  const base = "position: fixed; z-index: 9999;";
  switch (pos) {
    case "top-left":    return `${base} top: 24px; left: 24px;`;
    case "top-right":   return `${base} top: 24px; right: 24px;`;
    case "bottom-left": return `${base} bottom: 24px; left: 24px;`;
    default:            return `${base} bottom: 24px; right: 24px;`;
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// Styles — injected into shadow DOM so they don't leak into the host page
// ─────────────────────────────────────────────────────────────────────────────

function buildStyles(config) {
  const c = config.colors;

  return `
@import url("https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap");

:host { all: initial; }

.aisw,
.aisw * { box-sizing: border-box; }

.aisw {
  font-family: "Manrope", system-ui, -apple-system, sans-serif;
  color: ${c.text};
}

/* ── Panel ──────────────────────────────────────────────────────────────── */

.aisw-panel {
  width: 360px;
  max-width: 92vw;
  height: 620px;
  max-height: calc(100vh - 48px);
  background: ${c.surface};
  border: 1px solid ${c.border};
  border-radius: 24px;
  overflow: hidden;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.12);
  display: flex;
  flex-direction: column;
}

/* ── Header ─────────────────────────────────────────────────────────────── */

.aisw-header {
  background: ${c.accent};
  padding: 16px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-shrink: 0;
}

.aisw-title {
  font-weight: 700;
  font-size: 18px;
}

.aisw-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.aisw-subtitle {
  color: ${c.muted};
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.aisw-typing-inline {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: ${c.muted};
  font-size: 11px;
}

.aisw-typing-bubble {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: ${c.muted};
  font-size: 12px;
}

.aisw-typing-text { font-size: 11px; }

/* ── Typing dots ────────────────────────────────────────────────────────── */

.aisw-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: ${c.muted};
  display: inline-block;
  animation: aisw-bounce 1s ease-in-out infinite;
}
.aisw-dot:nth-child(2) { animation-delay: 0.15s; }
.aisw-dot:nth-child(3) { animation-delay: 0.30s; }

/* ── Messages ───────────────────────────────────────────────────────────── */

.aisw-messages {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: ${c.surface};
}

.aisw-bubble {
  width: 100%;
  padding: 12px 14px;
  border-radius: 14px;
  font-size: 14px;
  line-height: 1.5;
}

.aisw-bubble.assistant {
  background: #ffffff;
  color: ${c.text};
  align-self: stretch;
}

.aisw-bubble.user {
  background: ${c.primary};
  color: #ffffff;
  border-top-right-radius: 4px;
  align-self: flex-end;
  width: fit-content;
  max-width: 85%;
  white-space: pre-wrap;
}

/* Attachment bubble — sits on the user side but has transparent background
   so the chips read as their own visual element */
.aisw-bubble.user.aisw-bubble--attachments {
  background: transparent;
  padding: 4px 0;
  width: 100%;
  max-width: 100%;
}

/* ── In-chat attachment bubble ──────────────────────────────────────────── */
/*
  Rendered by <AttachmentBubble> inside the message list.
  Each chip shows either an image thumbnail or a file-type badge,
  plus the filename and size.
*/

.aisw-attachment-bubble {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: flex-end;
  width: 100%;
}

.aisw-attach-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  background: ${c.surfaceAlt};
  border: 1px solid ${c.border};
  border-radius: 12px;
  padding: 6px 10px;
  max-width: 260px;
  width: 100%;
}

/* Image thumbnail inside a sent attachment chip */
.aisw-attach-img {
  width: 44px;
  height: 44px;
  border-radius: 8px;
  object-fit: cover;
  border: 1px solid ${c.border};
  flex-shrink: 0;
}

/* File-type badge for non-image files */
.aisw-attach-icon {
  width: 44px;
  height: 44px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid ${c.border};
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  color: ${c.muted};
  flex-shrink: 0;
  text-align: center;
  line-height: 1.2;
}

.aisw-attach-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow: hidden;
  flex: 1;
}

.aisw-attach-name {
  font-size: 12px;
  font-weight: 600;
  color: ${c.text};
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.aisw-attach-size {
  font-size: 11px;
  color: ${c.muted};
}

/* ── Markdown prose ─────────────────────────────────────────────────────── */

.aisw-markdown { display: block; }
.aisw-markdown > *:first-child { margin-top: 0; }
.aisw-markdown > *:last-child  { margin-bottom: 0; }

.aisw-markdown p { margin: 0 0 10px; }
.aisw-markdown p:last-child { margin-bottom: 0; }

.aisw-markdown ul,
.aisw-markdown ol { margin: 0 0 10px 18px; padding: 0; }
.aisw-markdown li { margin-bottom: 4px; }

.aisw-markdown h1,
.aisw-markdown h2,
.aisw-markdown h3 { margin: 12px 0 6px; font-weight: 700; line-height: 1.3; }
.aisw-markdown h1 { font-size: 17px; }
.aisw-markdown h2 { font-size: 15px; }
.aisw-markdown h3 { font-size: 14px; }

.aisw-markdown blockquote {
  border-left: 3px solid ${c.border};
  margin: 0 0 10px;
  padding: 4px 12px;
  color: ${c.muted};
}

.aisw-markdown a { color: ${c.primary}; text-decoration: underline; }

/* ── Inline code ────────────────────────────────────────────────────────── */

.aisw-markdown :not(pre) > code {
  background: ${c.surfaceAlt};
  color: ${c.text};
  padding: 2px 6px;
  border-radius: 6px;
  font-family: "JetBrains Mono", "Fira Code", ui-monospace, monospace;
  font-size: 12px;
}

/* ── Code block ─────────────────────────────────────────────────────────── */

.aisw-codeblock {
  border: 1px solid ${c.border};
  border-radius: 12px;
  overflow: hidden;
  background: #0f1117;
  color: #e6e9ef;
  margin: 6px 0;
}
.aisw-markdown > .aisw-codeblock:first-child { margin-top: 0; }
.aisw-markdown > .aisw-codeblock:last-child  { margin-bottom: 0; }

.aisw-codebar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 7px 12px;
  background: #1a1d27;
  border-bottom: 1px solid rgba(255,255,255,0.08);
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.aisw-codelang {
  color: #cdd6f4;
  font-family: "JetBrains Mono", ui-monospace, monospace;
}

.aisw-copy {
  border: 1px solid rgba(255,255,255,0.25);
  background: transparent;
  color: #ffffff;
  border-radius: 999px;
  padding: 3px 9px;
  font-size: 11px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  font-family: inherit;
  transition: border-color 0.18s, color 0.18s;
}
.aisw-copy:hover               { border-color: rgba(255,255,255,0.55); }
.aisw-copy[data-copied="true"] { border-color: #7dd3fc; color: #7dd3fc; }

.aisw-codeblock pre  { margin: 0; padding: 12px; overflow-x: auto; }
.aisw-codeblock code {
  display: block;
  white-space: pre;
  font-family: "JetBrains Mono", "Fira Code", ui-monospace, SFMono-Regular,
    Menlo, Monaco, Consolas, "Courier New", monospace;
  font-size: 12px;
  line-height: 1.65;
}

/* ── highlight.js — One Dark colours ───────────────────────────────────── */

.hljs-keyword, .hljs-selector-tag, .hljs-tag { color: #c678dd; }
.hljs-string, .hljs-attr, .hljs-attribute    { color: #98c379; }
.hljs-number, .hljs-literal                  { color: #d19a66; }
.hljs-comment, .hljs-quote { color: #5c6370; font-style: italic; }
.hljs-title, .hljs-name, .hljs-selector-id, .hljs-selector-class { color: #61afef; }
.hljs-built_in, .hljs-builtin-name          { color: #e6c07b; }
.hljs-variable, .hljs-template-variable     { color: #e06c75; }
.hljs-type, .hljs-class .hljs-title         { color: #e5c07b; }
.hljs-symbol, .hljs-bullet, .hljs-link      { color: #56b6c2; }
.hljs-params                                { color: #abb2bf; }
.hljs-operator                              { color: #56b6c2; }
.hljs-punctuation                           { color: #abb2bf; }
.hljs-meta                                  { color: #abb2bf; }
.hljs-deletion                              { color: #e06c75; }
.hljs-addition                              { color: #98c379; }
.hljs-emphasis                              { font-style: italic; }
.hljs-strong                                { font-weight: bold; }

/* ── Table ──────────────────────────────────────────────────────────────── */

.aisw-table-wrap {
  width: 100%;
  overflow-x: auto;
  margin: 8px 0;
}

.aisw-markdown table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.aisw-markdown thead { background: ${c.surfaceAlt}; }

.aisw-markdown th,
.aisw-markdown td {
  border: 1px solid ${c.border};
  padding: 7px 10px;
  text-align: left;
  white-space: nowrap;
}

/* ── Input area ─────────────────────────────────────────────────────────── */

.aisw-input {
  padding: 14px 16px 16px;
  background: ${c.surface};
  flex-shrink: 0;
}

.aisw-input-shell {
  border: 1px solid ${c.border};
  border-radius: 18px;
  padding: 10px 12px 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: #ffffff;
  transition: border-color 0.2s ease;
}
.aisw-input-shell:focus-within { border-color: ${c.primary}; }

/* Pending-send attachment strip inside the input box */
.aisw-attachments {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 6px 2px 2px;
  max-height: 120px;
  overflow-y: auto;
}

.aisw-attachment {
  display: grid;
  grid-template-columns: 40px 1fr 24px;
  align-items: center;
  gap: 8px;
  background: ${c.surfaceAlt};
  border: 1px solid ${c.border};
  border-radius: 12px;
  padding: 6px 8px;
  width: 100%;
}

.aisw-attachment-thumb {
  width: 40px;
  height: 40px;
  border-radius: 8px;
  object-fit: cover;
  border: 1px solid ${c.border};
}

.aisw-attachment-icon {
  width: 40px;
  height: 40px;
  border-radius: 8px;
  background: #ffffff;
  border: 1px solid ${c.border};
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  color: ${c.muted};
  text-transform: uppercase;
}

.aisw-attachment-meta { display: flex; flex-direction: column; gap: 2px; overflow: hidden; }
.aisw-attachment-name {
  font-size: 12px; font-weight: 600; color: ${c.text};
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.aisw-attachment-size { font-size: 11px; color: ${c.muted}; }

.aisw-attachment-remove {
  width: 24px; height: 24px;
  border-radius: 50%;
  border: none;
  background: #ffffff;
  color: ${c.muted};
  display: inline-flex; align-items: center; justify-content: center;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
.aisw-attachment-remove:hover { background: ${c.primary}; color: #ffffff; }

.aisw-file-input { display: none; }

/* ── Textarea ───────────────────────────────────────────────────────────── */

.aisw-textarea {
  width: 100%;
  border: none; outline: none;
  background: transparent;
  resize: none;
  font-family: inherit;
  font-size: 14px;
  color: ${c.text};
  padding: 0 2px;
  line-height: 20px;
  min-height: 20px;
  max-height: 120px;
  overflow-y: hidden;
  display: block;
}
.aisw-textarea::placeholder { color: ${c.muted}; }

/* ── Toolbar row ────────────────────────────────────────────────────────── */

.aisw-input-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.aisw-tools     { display: flex; align-items: center; gap: 8px; }
.aisw-tool-spacer { width: 1px; height: 1px; }
.aisw-actions   { display: flex; align-items: center; gap: 6px; margin-left: auto; }

/* ── Icon buttons ───────────────────────────────────────────────────────── */

.aisw-icon {
  width: 30px; height: 30px;
  display: inline-flex; align-items: center; justify-content: center;
  border: none;
  background: #f1f3f6;
  color: #6b7280;
  padding: 0; cursor: pointer;
  border-radius: 50%;
  transition: background 0.15s;
}
.aisw-icon:hover:not(:disabled) { background: #e4e6ea; }
.aisw-icon:disabled              { opacity: 0.5; cursor: not-allowed; }

.aisw-send-btn { background: ${c.primary}; color: #ffffff; }
.aisw-send-btn:hover:not(:disabled) { background: ${c.primaryDark}; }

/* ── Spinner ────────────────────────────────────────────────────────────── */

.aisw-spinner {
  width: 15px; height: 15px;
  border: 2px solid rgba(255,255,255,0.35);
  border-top-color: #ffffff;
  border-radius: 50%;
  animation: aisw-spin 0.8s linear infinite;
}

/* ── FAB ────────────────────────────────────────────────────────────────── */

.aisw-fab {
  width: 56px; height: 56px;
  border-radius: 50%;
  border: none;
  background: linear-gradient(135deg, ${c.primary}, ${c.primaryDark});
  color: #fff;
  cursor: pointer;
  display: inline-flex; align-items: center; justify-content: center;
  box-shadow: 0 10px 24px rgba(0,0,0,0.18);
  transition: transform 0.15s, box-shadow 0.15s;
}
.aisw-fab:hover { transform: translateY(-2px); box-shadow: 0 14px 28px rgba(0,0,0,0.22); }

/* ── Keyframes ──────────────────────────────────────────────────────────── */

@keyframes aisw-bounce {
  0%, 100% { transform: translateY(0);    opacity: 0.5; }
  50%       { transform: translateY(-4px); opacity: 1;   }
}

@keyframes aisw-spin {
  from { transform: rotate(0deg); }
  to   { transform: rotate(360deg); }
}
`;
}

// ─────────────────────────────────────────────────────────────────────────────
// Mount — creates a shadow-DOM host and renders the widget into it
// ─────────────────────────────────────────────────────────────────────────────

function mountWidget(config) {
  const host = document.createElement("div");
  host.id = "ai-support-widget-root";
  host.style.cssText = positionStyles(config.position);
  document.body.appendChild(host);

  // Shadow DOM isolates our styles from the host page (and vice-versa)
  const shadow = host.attachShadow ? host.attachShadow({ mode: "open" }) : host;

  const style = document.createElement("style");
  style.textContent = buildStyles(config);
  shadow.appendChild(style);

  const appRoot = document.createElement("div");
  shadow.appendChild(appRoot);

  createRoot(appRoot).render(<Widget config={config} />);
  return { host, shadow };
}

// ─────────────────────────────────────────────────────────────────────────────
// Public API
// ─────────────────────────────────────────────────────────────────────────────

window.AISupportWidget = {
  init(options = {}) {
    return mountWidget(merge(DEFAULTS, options));
  },
};