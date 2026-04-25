import DOMPurify from "dompurify";
import { marked, Renderer } from "marked";
import hljs from "highlight.js/lib/common";

export const SESSIONS_KEY = "aisw_sessions";
export const ACTIVE_SESSION_KEY = "aisw_active_session";

export const COPY_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none">
  <rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
  <rect x="4" y="4" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
</svg>`;

export const TICK_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none">
  <polyline points="20 6 9 17 4 12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

export const DEFAULT_GREETING = "Hello! How can I help you today?";
export const IMAGE_EXTS = new Set(["jpg", "jpeg", "png", "gif", "webp"]);

function escapeAttr(value) {
  const text = String(value ?? "");
  return text
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

const RENDERER = new Renderer();

RENDERER.code = function (token) {
  const rawText = typeof token === "object" ? String(token.text ?? "") : String(token ?? "");
  const rawLang = typeof token === "object" ? String(token.lang ?? "") : "";
  const safeLang = rawLang.split(/\s/)[0].replace(/[^a-z0-9_+.-]/gi, "");

  let highlighted, language;
  if (safeLang && hljs.getLanguage(safeLang)) {
    highlighted = hljs.highlight(rawText, { language: safeLang, ignoreIllegals: true }).value;
    language = safeLang;
  } else {
    const auto = hljs.highlightAuto(rawText);
    highlighted = auto.value;
    language = auto.language || "text";
  }

  const label = (language || "text").replace(/[^a-z0-9_+.-]/gi, "");
  const copyAttr = escapeAttr(rawText);
  return `<div class="aisw-codeblock" data-language="${label}">
  <div class="aisw-codebar"><span class="aisw-codelang">${label}</span>
    <button class="aisw-copy" type="button" aria-label="Copy code" data-copy-text="${copyAttr}">${COPY_ICON}</button>
  </div>
  <pre><code class="hljs language-${label}">${highlighted}</code></pre>
</div>`;
};

RENDERER.link = function (token) {
  const href = String(token?.href ?? "");
  const title = token?.title ? ` title="${token.title}"` : "";
  const content = this.parser ? this.parser.parseInline(token?.tokens ?? []) : (token?.text ?? "");
  return `<a href="${href}" target="_blank" rel="noopener noreferrer"${title}>${content}</a>`;
};

RENDERER.table = function (token) {
  const inline = (cell) =>
    this.parser ? this.parser.parseInline(cell.tokens ?? []) : (cell.text ?? "");
  const ths = (token.header ?? [])
    .map((c) => `<th${c.align ? ` style="text-align:${c.align}"` : ""}>${inline(c)}</th>`)
    .join("");
  const trs = (token.rows ?? [])
    .map((row) =>
      "<tr>" + row.map((c) =>
        `<td${c.align ? ` style="text-align:${c.align}"` : ""}>${inline(c)}</td>`
      ).join("") + "</tr>"
    ).join("");
  return `<div class="aisw-table-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
};

const MARKED_OPTS = { renderer: RENDERER, gfm: true, breaks: false, pedantic: false };

export function renderMarkdown(text) {
  const raw = marked.parse(String(text ?? ""), MARKED_OPTS);
  return DOMPurify.sanitize(raw, { ADD_ATTR: ["data-language", "target", "rel", "style", "data-copy-text"] });
}

export function splitStreamingText(text) {
  const lines = text.split("\n");
  const fenceCount = (text.match(/^```/gm) || []).length;
  if (fenceCount % 2 !== 0) {
    for (let i = lines.length - 1; i >= 0; i--) {
      if (lines[i].startsWith("```")) {
        return { safe: lines.slice(0, i).join("\n"), unsafe: lines.slice(i).join("\n") };
      }
    }
    return { safe: "", unsafe: text };
  }

  let tableStartLine = -1;
  for (let i = lines.length - 1; i >= 0; i--) {
    const trimmed = lines[i].trim();
    if (trimmed === "") break;
    if (trimmed.startsWith("|") || trimmed.match(/^[-:| ]+$/)) {
      tableStartLine = i;
    } else {
      break;
    }
  }
  if (tableStartLine > 0) {
    return {
      safe: lines.slice(0, tableStartLine).join("\n"),
      unsafe: lines.slice(tableStartLine).join("\n"),
    };
  }

  return { safe: text, unsafe: "" };
}

export function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return "";
  const units = ["B", "KB", "MB", "GB"];
  let size = bytes;
  let i = 0;
  while (size >= 1024 && i < units.length - 1) {
    size /= 1024;
    i++;
  }
  return `${size.toFixed(size >= 10 || i === 0 ? 0 : 1)} ${units[i]}`;
}

export function createSessionId() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  return `sess-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function loadStoredSessions() {
  try {
    const raw = localStorage.getItem(SESSIONS_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === "string") : [];
  } catch (_) {
    return [];
  }
}

export function saveStoredSessions(ids) {
  try {
    localStorage.setItem(SESSIONS_KEY, JSON.stringify(ids));
  } catch (_) {
    // ignore
  }
}

export function loadActiveSessionId() {
  try {
    const id = localStorage.getItem(ACTIVE_SESSION_KEY);
    return typeof id === "string" && id.trim() ? id : "";
  } catch (_) {
    return "";
  }
}

export function saveActiveSessionId(id) {
  try {
    if (id) localStorage.setItem(ACTIVE_SESSION_KEY, id);
    else localStorage.removeItem(ACTIVE_SESSION_KEY);
  } catch (_) {
    // ignore
  }
}

export function execCommandCopy(text) {
  const el = Object.assign(document.createElement("textarea"), { value: text });
  el.style.cssText = "position:fixed;top:-9999px;left:-9999px;opacity:0";
  document.body.appendChild(el);
  el.focus();
  el.select();
  try {
    document.execCommand("copy");
  } catch (_) {
    // ignore
  }
  document.body.removeChild(el);
}

export function copyText(text) {
  if (navigator.clipboard?.writeText) {
    return navigator.clipboard.writeText(text).catch(() => execCommandCopy(text));
  }
  execCommandCopy(text);
  return Promise.resolve();
}

export function emitWidgetEvent(type, detail) {
  try {
    window.dispatchEvent(new CustomEvent(type, { detail }));
  } catch (_) {
    // ignore
  }
  try {
    document.dispatchEvent(new CustomEvent(type, { detail }));
  } catch (_) {
    // ignore
  }
}
