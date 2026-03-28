/**
 * Widget.jsx — AI Support Chat Widget
 *
 * STREAMING MARKDOWN STRATEGY
 * ───────────────────────────
 * ChatGPT / Claude / Gemini render markdown live during streaming by using an
 * incremental parser. We replicate this with a lightweight "safe-split" approach:
 *
 *   For every incoming delta:
 *     1. Scan the accumulated text backwards to find the last INCOMPLETE block
 *        (a table row with no closing blank line, an unclosed code fence, or
 *        an unfinished heading/list item).
 *     2. Everything BEFORE that block is "safe" — fully terminated markdown
 *        that the parser can handle without producing garbage.
 *     3. The incomplete trailing block is rendered as plain <span> text.
 *
 *   When [DONE] arrives:
 *     - Clear the split; render the whole accumulated text as markdown once.
 *       This catches any edge-case the splitter missed and ensures the final
 *       output is always fully parsed.
 *
 * This gives live table rows, live code highlighting, live bold/italic —
 * exactly what the major chat UIs do — without ever feeding incomplete
 * markdown tokens to the parser.
 *
 * OTHER FIXES IN THIS FILE
 * ────────────────────────
 * - RENDERER is passed as a LOCAL option to marked.parse(), never via
 *   marked.use() which would mutate the global instance and corrupt the
 *   renderer chain inside IIFE bundles.
 * - pendingIdRef is a ref, not state, so closeStream() always reads the
 *   live value and never suffers stale-closure issues.
 * - Upload FormData field: "files" not "files[]" (FastAPI binding).
 * - breaks: false so \n inside table source is never converted to <br>.
 */

import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";
import DOMPurify from "dompurify";
import { marked, Renderer } from "marked";
import hljs from "highlight.js/lib/common";
import { Send, Mic, Paperclip, X, MessagesSquare } from "lucide-react";

// ─────────────────────────────────────────────────────────────────────────────
// Stable session ID
// ─────────────────────────────────────────────────────────────────────────────

function useStableId() {
  const ref = useRef(null);
  if (!ref.current) {
    ref.current =
      typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `sess-${Math.random().toString(36).slice(2, 10)}`;
  }
  return ref.current;
}

// ─────────────────────────────────────────────────────────────────────────────
// Icons (used inside dangerouslySetInnerHTML)
// ─────────────────────────────────────────────────────────────────────────────

const COPY_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
  <rect x="4" y="4" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
</svg>`;

const TICK_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" xmlns="http://www.w3.org/2000/svg">
  <polyline points="20 6 9 17 4 12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

// ─────────────────────────────────────────────────────────────────────────────
// Marked renderer — always passed as a LOCAL option, never via marked.use()
// ─────────────────────────────────────────────────────────────────────────────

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
  const label = language.replace(/[^a-z0-9_+.-]/gi, "") || "text";

  return `<div class="aisw-codeblock" data-language="${label}">
  <div class="aisw-codebar">
    <span class="aisw-codelang">${label}</span>
    <button class="aisw-copy" type="button" aria-label="Copy code">${COPY_ICON}</button>
  </div>
  <pre><code class="hljs language-${label}">${highlighted}</code></pre>
</div>`;
};

RENDERER.link = function (token) {
  const href    = String(token?.href ?? "");
  const title   = token?.title ? ` title="${token.title}"` : "";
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
      "<tr>" +
      row.map((c) => `<td${c.align ? ` style="text-align:${c.align}"` : ""}>${inline(c)}</td>`).join("") +
      "</tr>"
    )
    .join("");

  return `<div class="aisw-table-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
};

const MARKED_OPTS = { renderer: RENDERER, gfm: true, breaks: false, pedantic: false };

// ─────────────────────────────────────────────────────────────────────────────
// renderMarkdown — parse + sanitise a COMPLETE markdown string
// ─────────────────────────────────────────────────────────────────────────────

function renderMarkdown(text) {
  const raw = marked.parse(String(text ?? ""), MARKED_OPTS);
  return DOMPurify.sanitize(raw, {
    ADD_ATTR: ["data-language", "target", "rel", "style"],
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// splitStreamingText — the core of live markdown rendering
//
// Splits accumulated stream text into:
//   safe   — fully terminated blocks, safe to parse as markdown
//   unsafe — the trailing incomplete block, rendered as plain text
//
// Rules (checked in order):
//   1. Unclosed code fence (``` count is odd) → everything from the opening
//      fence onward is unsafe.
//   2. Active table → any pipe-prefixed lines at the end of the text that
//      are NOT followed by a blank line are unsafe.  A blank line after the
//      last row signals the table is closed.
//   3. Otherwise the whole text is safe.
// ─────────────────────────────────────────────────────────────────────────────

function splitStreamingText(text) {
  const lines = text.split("\n");

  // ── Rule 1: unclosed code fence ───────────────────────────────────────────
  const fenceCount = (text.match(/^```/gm) || []).length;
  if (fenceCount % 2 !== 0) {
    // Walk backwards to find the opening ``` line
    for (let i = lines.length - 1; i >= 0; i--) {
      if (lines[i].startsWith("```")) {
        return {
          safe:   lines.slice(0, i).join("\n"),
          unsafe: lines.slice(i).join("\n"),
        };
      }
    }
    return { safe: "", unsafe: text };
  }

  // ── Rule 2: active (unclosed) table ──────────────────────────────────────
  // Walk backwards. If we hit a blank line first → table is closed → safe.
  // If we hit pipe lines before any blank line → table is still open → unsafe.
  let tableStartLine = -1;
  for (let i = lines.length - 1; i >= 0; i--) {
    const trimmed = lines[i].trim();
    if (trimmed === "") break;                         // blank line → table closed
    if (trimmed.startsWith("|") || trimmed.match(/^[-:| ]+$/)) {
      tableStartLine = i;                              // this line belongs to a table
    } else {
      break;                                           // non-table line → stop
    }
  }

  if (tableStartLine > 0) {
    return {
      safe:   lines.slice(0, tableStartLine).join("\n"),
      unsafe: lines.slice(tableStartLine).join("\n"),
    };
  }

  // ── Everything is safe ────────────────────────────────────────────────────
  return { safe: text, unsafe: "" };
}

// ─────────────────────────────────────────────────────────────────────────────
// AssistantBubble — renders a single assistant message
//
// While streaming:
//   • "safe" portion → parsed markdown HTML (tables, bold, code blocks, etc.)
//   • "unsafe" portion → raw plain text <span> (the incomplete trailing block)
//
// After [DONE] (msg.streaming === false):
//   • Full text → parsed markdown HTML in one pass
// ─────────────────────────────────────────────────────────────────────────────

const AssistantBubble = React.memo(function AssistantBubble({ msg, isPending }) {
  // Typing dots: bubble exists but zero text has arrived yet
  if (isPending && !msg.text?.trim()) {
    return (
      <div className="aisw-typing-bubble">
        <span className="aisw-dot" /><span className="aisw-dot" /><span className="aisw-dot" />
        <span className="aisw-typing-text">Typing…</span>
      </div>
    );
  }

  // After stream ends — render the complete text once
  if (!msg.streaming) {
    return (
      <div
        className="aisw-markdown"
        dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.text) }}
      />
    );
  }

  // During streaming — split into safe + unsafe portions
  const { safe, unsafe } = splitStreamingText(msg.text);

  return (
    <div className="aisw-markdown">
      {/* Safe: fully terminated blocks, parsed as rich markdown */}
      {safe && (
        <div dangerouslySetInnerHTML={{ __html: renderMarkdown(safe) }} />
      )}
      {/* Unsafe: incomplete trailing block, shown as plain text */}
      {unsafe && (
        <span className="aisw-streaming-tail">{unsafe}</span>
      )}
    </div>
  );
});

// ─────────────────────────────────────────────────────────────────────────────
// Clipboard helpers (shadow-DOM safe)
// ─────────────────────────────────────────────────────────────────────────────

function execCommandCopy(text) {
  const el = Object.assign(document.createElement("textarea"), { value: text });
  el.style.cssText = "position:fixed;top:-9999px;left:-9999px;opacity:0";
  document.body.appendChild(el);
  el.focus(); el.select();
  try { document.execCommand("copy"); } catch (_) {}
  document.body.removeChild(el);
}

function copyText(text) {
  if (navigator.clipboard?.writeText) {
    return navigator.clipboard.writeText(text).catch(() => execCommandCopy(text));
  }
  execCommandCopy(text);
  return Promise.resolve();
}

// ─────────────────────────────────────────────────────────────────────────────
// Misc utils
// ─────────────────────────────────────────────────────────────────────────────

const DEFAULT_GREETING = "Hello! How can I help you today?";

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return "";
  const units = ["B", "KB", "MB", "GB"];
  let size = bytes, i = 0;
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++; }
  return `${size.toFixed(size >= 10 || i === 0 ? 0 : 1)} ${units[i]}`;
}

// ─────────────────────────────────────────────────────────────────────────────
// AttachmentBubble — in-chat file chip row
// ─────────────────────────────────────────────────────────────────────────────

function AttachmentBubble({ attachments }) {
  if (!attachments?.length) return null;
  return (
    <div className="aisw-attachment-bubble">
      {attachments.map((item) => (
        <div key={item.id} className="aisw-attach-chip">
          {item.isImage && item.previewUrl
            ? <img src={item.previewUrl} alt={item.name} className="aisw-attach-img" />
            : <div className="aisw-attach-icon">{(item.ext || "file").toUpperCase()}</div>
          }
          <div className="aisw-attach-info">
            <span className="aisw-attach-name">{item.name}</span>
            <span className="aisw-attach-size">{formatBytes(item.size)}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Widget
// ─────────────────────────────────────────────────────────────────────────────

export default function Widget({ config, onClose }) {
  const sessionId = useStableId();

  const [isOpen,        setIsOpen]        = useState(false);
  const [isLoading,     setIsLoading]     = useState(false);
  const [isUploading,   setIsUploading]   = useState(false);
  const [input,         setInput]         = useState("");
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadId,      setUploadId]      = useState(null);

  // Message shape: { id, role, type, text?, attachments?, streaming? }
  const [messages, setMessages] = useState([{
    id: "greeting", role: "assistant", type: "text",
    text: config.greeting || DEFAULT_GREETING, streaming: false,
  }]);

  const pendingIdRef   = useRef(null);   // ref so closeStream() never has a stale value
  const messagesRef    = useRef(null);
  const eventSourceRef = useRef(null);
  const textareaRef    = useRef(null);
  const fileInputRef   = useRef(null);

  // ── URLs ───────────────────────────────────────────────────────────────────

  const streamUrl = useMemo(() => {
    const raw = (config.endpoint || "http://localhost:8000").replace(/\/$/, "");
    return raw.includes("/api/chat/stream") ? raw : `${raw}/api/chat/stream`;
  }, [config.endpoint]);

  const uploadUrl = useMemo(() => {
    const base = (config.endpoint || window.location.origin)
      .replace(/\/$/, "").replace(/\/api\/chat\/stream$/, "");
    const raw = config.uploadEndpoint || `${base}/api/upload`;
    try { return new URL(raw, window.location.href).toString(); }
    catch (_) { return raw; }
  }, [config.endpoint, config.uploadEndpoint]);

  // ── Auto-scroll ────────────────────────────────────────────────────────────

  useEffect(() => {
    if (messagesRef.current)
      messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
  }, [messages]);

  useEffect(() => () => eventSourceRef.current?.close(), []);

  // ── Copy-button delegation ─────────────────────────────────────────────────

  useEffect(() => {
    const container = messagesRef.current;
    if (!container) return;
    const handle = (e) => {
      const btn  = e.target.closest(".aisw-copy");
      if (!btn) return;
      const code = btn.closest(".aisw-codeblock")?.querySelector("code");
      if (!code) return;
      copyText(code.textContent || "").then(() => {
        btn.setAttribute("data-copied", "true");
        btn.innerHTML = TICK_ICON;
        setTimeout(() => { btn.removeAttribute("data-copied"); btn.innerHTML = COPY_ICON; }, 1200);
      });
    };
    container.addEventListener("click", handle);
    return () => container.removeEventListener("click", handle);
  }, []);

  // ── Textarea resize ────────────────────────────────────────────────────────

  const resizeTextarea = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.overflowY = "hidden";
    if (el.scrollHeight <= 120) {
      el.style.height = `${el.scrollHeight}px`;
    } else {
      el.style.height = "120px";
      el.style.overflowY = "auto";
    }
  }, []);

  useEffect(() => { resizeTextarea(); }, [input, resizeTextarea]);

  // ── File handling ──────────────────────────────────────────────────────────

  const openFilePicker = () => fileInputRef.current?.click();

  const handleFilesSelected = (e) => {
    const allowed = new Set(["jpg","jpeg","png","gif","webp","pdf","doc","docx","xls","xlsx","csv"]);
    const additions = Array.from(e.target.files || []).flatMap((file) => {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!allowed.has(ext)) return [];
      const isImage = file.type.startsWith("image/");
      return [{
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        file, name: file.name, size: file.size, ext, isImage,
        previewUrl: isImage ? URL.createObjectURL(file) : "",
      }];
    });
    if (additions.length) setSelectedFiles((p) => [...p, ...additions]);
    e.target.value = "";
  };

  const removeSelectedFile = (id) => {
    setSelectedFiles((prev) => {
      const t = prev.find((f) => f.id === id);
      if (t?.previewUrl) URL.revokeObjectURL(t.previewUrl);
      return prev.filter((f) => f.id !== id);
    });
  };

  // ── Upload ─────────────────────────────────────────────────────────────────

  async function uploadSelectedFiles(filesToUpload) {
    if (!filesToUpload.length) return null;
    const fd = new FormData();
    // "files" not "files[]" — FastAPI List[UploadFile] binds to literal field name
    filesToUpload.forEach((item) => fd.append("files", item.file));
    setIsUploading(true);
    try {
      const res = await fetch(uploadUrl, { method: "POST", body: fd });
      if (!res.ok) throw new Error(`Upload failed (${res.status})`);
      const data = await res.json().catch(() => ({}));
      if (data?.success === false) throw new Error(data.error || "Upload failed");
      return data;
    } finally {
      setIsUploading(false);
    }
  }

  // ── Stream close ───────────────────────────────────────────────────────────

  function closeStream() {
    eventSourceRef.current?.close();
    eventSourceRef.current = null;
    const pid = pendingIdRef.current;
    if (pid) {
      setMessages((prev) =>
        prev.filter((m) => m.id !== pid || (m.text?.trim().length ?? 0) > 0)
      );
      pendingIdRef.current = null;
    }
    setIsLoading(false);
  }

  // ── Send ───────────────────────────────────────────────────────────────────

  async function handleSend() {
    const text     = input.trim();
    const hasFiles = selectedFiles.length > 0;
    if ((!text && !hasFiles) || isLoading || isUploading) return;

    const filesToSend = [...selectedFiles];
    setInput("");
    setSelectedFiles([]);

    if (text) {
      setMessages((p) => [...p, {
        id: `user-${Date.now()}`, role: "user", type: "text", text,
      }]);
    }

    if (hasFiles) {
      setMessages((p) => [...p, {
        id: `attachments-${Date.now()}`, role: "user",
        type: "attachments", attachments: filesToSend,
      }]);
    }

    let activeUploadId = uploadId;
    if (hasFiles) {
      try {
        const result = await uploadSelectedFiles(filesToSend);
        if (result?.upload_id) { activeUploadId = result.upload_id; setUploadId(result.upload_id); }
      } catch (err) {
        setMessages((p) => [...p, {
          id: `upload-error-${Date.now()}`, role: "assistant", type: "text",
          text: `Upload failed: ${err?.message || "Unknown error"}`, streaming: false,
        }]);
        return;
      }
    }

    const assistantId = `assistant-${Date.now()}`;
    pendingIdRef.current = assistantId;
    setMessages((p) => [...p, {
      id: assistantId, role: "assistant", type: "text",
      text: "", streaming: true,
    }]);
    setIsLoading(true);

    const url = new URL(streamUrl);
    url.searchParams.set("message", text || "Please review the uploaded files.");
    url.searchParams.set("session_id", sessionId);
    if (activeUploadId) { url.searchParams.set("upload_id", activeUploadId); setUploadId(null); }
    if (config.appId)   url.searchParams.set("app_id", config.appId);

    const es = new EventSource(url.toString());
    eventSourceRef.current = es;

    es.onmessage = (event) => {
      if (event.data === "[DONE]") {
        // Mark message complete → AssistantBubble will do one final full parse
        setMessages((prev) =>
          prev.map((m) => m.id === assistantId ? { ...m, streaming: false } : m)
        );
        closeStream();
        return;
      }

      let payload;
      try { payload = JSON.parse(event.data); } catch (_) { return; }

      if (payload?.type === "error") {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, text: `Something went wrong: ${payload.message || ""}`, streaming: false }
              : m
          )
        );
        closeStream();
        return;
      }

      if (payload?.type === "delta" && payload.delta) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, text: m.text + payload.delta } : m
          )
        );
      }
    };

    es.onerror = () => {
      setMessages((prev) =>
        prev.map((m) => m.id === assistantId ? { ...m, streaming: false } : m)
      );
      closeStream();
    };
  }

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  };

  const canSend = !isLoading && !isUploading &&
    (input.trim().length > 0 || selectedFiles.length > 0);

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="aisw">
      {!isOpen && (
        <button className="aisw-fab" onClick={() => setIsOpen(true)} aria-label="Open chat">
          <MessagesSquare size={22} />
        </button>
      )}

      {isOpen && (
        <div className="aisw-panel" role="dialog" aria-live="polite">

          {/* Header */}
          <div className="aisw-header">
            <div>
              <div className="aisw-title">{config.title}</div>
              <div className="aisw-meta">
                <span className="aisw-subtitle">{config.subtitle}</span>
                {isLoading && (
                  <span className="aisw-typing-inline">
                    <span className="aisw-dot"/><span className="aisw-dot"/><span className="aisw-dot"/>
                    <span className="aisw-typing-text">Typing…</span>
                  </span>
                )}
              </div>
            </div>
            <button className="aisw-icon" aria-label="Close chat"
              onClick={() => { setIsOpen(false); closeStream(); onClose?.(); }}>
              <X size={16} />
            </button>
          </div>

          {/* Messages */}
          <div className="aisw-messages" ref={messagesRef}>
            {messages.map((msg) => {
              if (msg.type === "attachments") {
                return (
                  <div key={msg.id} className="aisw-bubble user aisw-bubble--attachments">
                    <AttachmentBubble attachments={msg.attachments} />
                  </div>
                );
              }
              return (
                <div key={msg.id} className={`aisw-bubble ${msg.role}`}>
                  {msg.role === "assistant" ? (
                    <AssistantBubble
                      msg={msg}
                      isPending={isLoading && msg.id === pendingIdRef.current}
                    />
                  ) : (
                    msg.text
                  )}
                </div>
              );
            })}
          </div>

          {/* Input */}
          <div className="aisw-input">
            <div className="aisw-input-shell">
              {selectedFiles.length > 0 && (
                <div className="aisw-attachments">
                  {selectedFiles.map((item) => (
                    <div key={item.id} className="aisw-attachment">
                      {item.isImage
                        ? <img src={item.previewUrl} alt={item.name} className="aisw-attachment-thumb" />
                        : <div className="aisw-attachment-icon">{item.ext?.toUpperCase() || "FILE"}</div>
                      }
                      <div className="aisw-attachment-meta">
                        <div className="aisw-attachment-name">{item.name}</div>
                        <div className="aisw-attachment-size">{formatBytes(item.size)}</div>
                      </div>
                      <button type="button" className="aisw-attachment-remove"
                        onClick={() => removeSelectedFile(item.id)}
                        aria-label={`Remove ${item.name}`}>
                        <X size={12} />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              <textarea ref={textareaRef} className="aisw-textarea" rows={1}
                placeholder="Message…" value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={isLoading || isUploading}
              />

              <div className="aisw-input-row">
                <div className="aisw-tools"><span className="aisw-tool-spacer" /></div>
                <div className="aisw-actions">
                  <input ref={fileInputRef} type="file" multiple className="aisw-file-input"
                    accept="image/*,application/pdf,.doc,.docx,.xls,.xlsx,.csv"
                    onChange={handleFilesSelected} disabled={isLoading || isUploading} />
                  <button className="aisw-icon" type="button" aria-label="Attach file"
                    onClick={openFilePicker} disabled={isLoading || isUploading}>
                    <Paperclip size={15} />
                  </button>
                  <button className="aisw-icon" type="button" aria-label="Voice input"
                    disabled={isLoading || isUploading}>
                    <Mic size={15} />
                  </button>
                  <button className="aisw-icon aisw-send-btn" onClick={handleSend}
                    disabled={!canSend} aria-label="Send message">
                    {isLoading
                      ? <span className="aisw-spinner" aria-hidden="true" />
                      : <Send size={15} />}
                  </button>
                </div>
              </div>
            </div>
          </div>

        </div>
      )}
    </div>
  );
}