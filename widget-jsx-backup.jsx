/**
 * Widget.jsx — AI Support Chat Widget
 *
 * Key architecture decisions:
 *
 * 1. MARKDOWN: The renderer is passed as a LOCAL option to marked.parse() on
 *    every call — we never call marked.use() which mutates the global marked
 *    instance and can corrupt the renderer chain across re-renders / IIFE bundles.
 *
 * 2. STREAMING vs RENDER: While a stream is live, the assistant bubble shows
 *    raw plain text (no markdown parsing). When [DONE] arrives we flip
 *    msg.streaming = false and React re-renders with full markdown. This prevents
 *    partial table markdown (incomplete rows) from being parsed and silently dropped.
 *    The streaming flag is stored IN the message object so it travels with the
 *    correct message through every setState batch — no stale-closure bugs.
 *
 * 3. UPLOAD: FormData field name is "files" (not "files[]") to match FastAPI's
 *    List[UploadFile] = File(...) parameter binding.
 *
 * 4. DOMPURIFY: table/thead/tbody/tr/th/td are in DOMPurify's default allow-list,
 *    so no ADD_TAGS needed for tables. ADD_ATTR includes "style" for column
 *    alignment and "data-language"/"target"/"rel" for code blocks and links.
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
// SVG icons (used inside dangerouslySetInnerHTML)
// ─────────────────────────────────────────────────────────────────────────────

const COPY_ICON_SVG = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
  <rect x="4" y="4" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
</svg>`;

const TICK_ICON_SVG = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none" xmlns="http://www.w3.org/2000/svg">
  <polyline points="20 6 9 17 4 12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

// ─────────────────────────────────────────────────────────────────────────────
// Markdown renderer — built once, passed as a LOCAL option to marked.parse().
// NEVER call marked.use(renderer) — that mutates the global marked instance
// and corrupts the renderer chain when the module is bundled or reloaded.
// ─────────────────────────────────────────────────────────────────────────────

const RENDERER = new Renderer();

// Code blocks — syntax highlighted, with copy button
RENDERER.code = function (token) {
  const rawText = typeof token === "object" ? String(token.text ?? "") : String(token ?? "");
  const rawLang = typeof token === "object" ? String(token.lang ?? "") : "";
  const safeLang = rawLang.split(/\s/)[0].replace(/[^a-z0-9_+.-]/gi, "");

  let highlighted = "";
  let language = "text";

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
    <button class="aisw-copy" type="button" aria-label="Copy code">${COPY_ICON_SVG}</button>
  </div>
  <pre><code class="hljs language-${label}">${highlighted}</code></pre>
</div>`;
};

// Links — open in new tab
RENDERER.link = function (token) {
  const href    = String(token?.href ?? "");
  const title   = token?.title ? ` title="${token.title}"` : "";
  const content = this.parser ? this.parser.parseInline(token?.tokens ?? []) : (token?.text ?? "");
  return `<a href="${href}" target="_blank" rel="noopener noreferrer"${title}>${content}</a>`;
};

// Tables — built directly from token arrays, bypassing marked's internal
// tablerow/tablecell pipeline which expects token objects, not strings.
RENDERER.table = function (token) {
  // Helper: render inline tokens inside a cell (bold, code, links etc.)
  const inline = (cell) =>
    this.parser ? this.parser.parseInline(cell.tokens ?? []) : (cell.text ?? "");

  const headerCells = (token.header ?? [])
    .map((cell) => {
      const align = cell.align ? ` style="text-align:${cell.align}"` : "";
      return `<th${align}>${inline(cell)}</th>`;
    })
    .join("");

  const bodyRows = (token.rows ?? [])
    .map((row) => {
      const cells = row
        .map((cell) => {
          const align = cell.align ? ` style="text-align:${cell.align}"` : "";
          return `<td${align}>${inline(cell)}</td>`;
        })
        .join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");

  return `<div class="aisw-table-wrap"><table><thead><tr>${headerCells}</tr></thead><tbody>${bodyRows}</tbody></table></div>`;
};

// Marked parse options — renderer passed locally, never via marked.use()
const MARKED_OPTS = { renderer: RENDERER, gfm: true, breaks: false, pedantic: false };

// ─────────────────────────────────────────────────────────────────────────────
// renderMarkdown — parse + sanitise
// ─────────────────────────────────────────────────────────────────────────────

function renderMarkdown(text) {
  // Pass renderer as a local option — does NOT mutate the global marked instance
  const raw = marked.parse(String(text ?? ""), MARKED_OPTS);
  return DOMPurify.sanitize(raw, {
    // style attr needed for text-align on th/td (column alignment)
    // table tags are in DOMPurify's default allow-list already
    ADD_ATTR: ["data-language", "target", "rel", "style"],
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// Clipboard helpers (shadow-DOM safe)
// ─────────────────────────────────────────────────────────────────────────────

function execCommandCopy(text) {
  const el = document.createElement("textarea");
  el.value = text;
  el.style.cssText = "position:fixed;top:-9999px;left:-9999px;opacity:0";
  document.body.appendChild(el);
  el.focus();
  el.select();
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
  let size = bytes;
  let i = 0;
  while (size >= 1024 && i < units.length - 1) { size /= 1024; i++; }
  return `${size.toFixed(size >= 10 || i === 0 ? 0 : 1)} ${units[i]}`;
}

// ─────────────────────────────────────────────────────────────────────────────
// AttachmentBubble — in-chat file preview row
// ─────────────────────────────────────────────────────────────────────────────

function AttachmentBubble({ attachments }) {
  if (!attachments?.length) return null;
  return (
    <div className="aisw-attachment-bubble">
      {attachments.map((item) => (
        <div key={item.id} className="aisw-attach-chip">
          {item.isImage && item.previewUrl ? (
            <img src={item.previewUrl} alt={item.name} className="aisw-attach-img" />
          ) : (
            <div className="aisw-attach-icon">{(item.ext || "file").toUpperCase()}</div>
          )}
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
// AssistantBubble — renders plain text while streaming, markdown when done.
// Accepts the full message object so it can read msg.streaming without
// the parent needing to pass separate props.
// ─────────────────────────────────────────────────────────────────────────────

const AssistantBubble = React.memo(function AssistantBubble({ msg, isCurrentlyStreaming }) {
  // Show typing dots when the bubble exists but no text has arrived yet
  if (isCurrentlyStreaming && !msg.text?.trim()) {
    return (
      <div className="aisw-typing-bubble">
        <span className="aisw-dot" /><span className="aisw-dot" /><span className="aisw-dot" />
        <span className="aisw-typing-text">Typing…</span>
      </div>
    );
  }

  if (msg.streaming) {
    // Chunks still arriving — render raw text. A partial table like:
    //   | A | B |
    //   |---|---|
    //   | 1 |
    // would confuse marked and cause the whole table to be silently dropped.
    return <div className="aisw-markdown aisw-streaming">{msg.text}</div>;
  }

  // Stream complete — parse the full text once.
  return (
    <div
      className="aisw-markdown"
      dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.text) }}
    />
  );
});

// ─────────────────────────────────────────────────────────────────────────────
// Main Widget
// ─────────────────────────────────────────────────────────────────────────────

export default function Widget({ config, onClose }) {
  const sessionId = useStableId();

  const [isOpen,      setIsOpen]      = useState(false);
  const [isLoading,   setIsLoading]   = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [input,       setInput]       = useState("");
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadId,      setUploadId]      = useState(null);

  // Message shape: { id, role, type, text?, attachments?, streaming? }
  //   streaming: true  = chunks arriving, render as plain text
  //   streaming: false = complete, safe to renderMarkdown()
  const [messages, setMessages] = useState([{
    id: "greeting", role: "assistant", type: "text",
    text: config.greeting || DEFAULT_GREETING, streaming: false,
  }]);

  // The id of the assistant bubble currently being streamed into
  const pendingIdRef    = useRef(null);
  const messagesRef     = useRef(null);
  const eventSourceRef  = useRef(null);
  const textareaRef     = useRef(null);
  const fileInputRef    = useRef(null);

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
    if (messagesRef.current) {
      messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
    }
  }, [messages]);

  // ── Cleanup on unmount ─────────────────────────────────────────────────────

  useEffect(() => () => eventSourceRef.current?.close(), []);

  // ── Copy-button delegation ─────────────────────────────────────────────────

  useEffect(() => {
    const container = messagesRef.current;
    if (!container) return;
    function handleCopy(e) {
      const btn  = e.target.closest(".aisw-copy");
      if (!btn) return;
      const code = btn.closest(".aisw-codeblock")?.querySelector("code");
      if (!code) return;
      copyText(code.textContent || "").then(() => {
        btn.setAttribute("data-copied", "true");
        btn.innerHTML = TICK_ICON_SVG;
        setTimeout(() => { btn.removeAttribute("data-copied"); btn.innerHTML = COPY_ICON_SVG; }, 1200);
      });
    }
    container.addEventListener("click", handleCopy);
    return () => container.removeEventListener("click", handleCopy);
  }, []);

  // ── Textarea auto-resize ───────────────────────────────────────────────────

  const resizeTextarea = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    const MAX_H = 120;
    el.style.height = "auto";
    el.style.overflowY = "hidden";
    if (el.scrollHeight <= MAX_H) {
      el.style.height = `${el.scrollHeight}px`;
    } else {
      el.style.height = `${MAX_H}px`;
      el.style.overflowY = "auto";
    }
  }, []);

  useEffect(() => { resizeTextarea(); }, [input, resizeTextarea]);

  // ── File selection ─────────────────────────────────────────────────────────

  function openFilePicker() { fileInputRef.current?.click(); }

  function handleFilesSelected(e) {
    const allowed = new Set(["jpg","jpeg","png","gif","webp","pdf","doc","docx","xls","xlsx","csv"]);
    const additions = Array.from(e.target.files || []).flatMap((file) => {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!allowed.has(ext)) return [];
      const isImage = file.type.startsWith("image/");
      return [{ id: `${Date.now()}-${Math.random().toString(36).slice(2,8)}`,
        file, name: file.name, size: file.size, ext, isImage,
        previewUrl: isImage ? URL.createObjectURL(file) : "" }];
    });
    if (additions.length) setSelectedFiles((p) => [...p, ...additions]);
    e.target.value = "";
  }

  function removeSelectedFile(id) {
    setSelectedFiles((prev) => {
      const t = prev.find((f) => f.id === id);
      if (t?.previewUrl) URL.revokeObjectURL(t.previewUrl);
      return prev.filter((f) => f.id !== id);
    });
  }

  // ── Upload ─────────────────────────────────────────────────────────────────
  // Field name is "files" (not "files[]") — FastAPI binds List[UploadFile]
  // to the literal field name, PHP bracket notation is not stripped.

  async function uploadSelectedFiles(filesToUpload) {
    if (!filesToUpload.length) return null;
    const fd = new FormData();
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
  // Uses pendingIdRef (not state) to avoid stale-closure issues.

  function closeStream() {
    eventSourceRef.current?.close();
    eventSourceRef.current = null;
    const pid = pendingIdRef.current;
    if (pid) {
      // Remove the pending bubble only if it never received any text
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

    // User text bubble
    if (text) {
      setMessages((p) => [...p, { id: `user-${Date.now()}`, role: "user", type: "text", text }]);
    }

    // Attachment preview bubble (uses local blob URLs — available before upload)
    if (hasFiles) {
      setMessages((p) => [...p, {
        id: `attachments-${Date.now()}`, role: "user",
        type: "attachments", attachments: filesToSend,
      }]);
    }

    // Upload
    let activeUploadId = uploadId;
    if (hasFiles) {
      try {
        const result = await uploadSelectedFiles(filesToSend);
        if (result?.upload_id) { activeUploadId = result.upload_id; setUploadId(result.upload_id); }
      } catch (err) {
        setMessages((p) => [...p, {
          id: `upload-error-${Date.now()}`, role: "assistant",
          type: "text", text: `Upload failed: ${err?.message || "Unknown error"}`, streaming: false,
        }]);
        return;
      }
    }

    // Create empty streaming assistant bubble
    const assistantId = `assistant-${Date.now()}`;
    pendingIdRef.current = assistantId;
    setMessages((p) => [...p, {
      id: assistantId, role: "assistant", type: "text",
      text: "", streaming: true,   // <-- streaming:true while chunks arrive
    }]);
    setIsLoading(true);

    // Open EventSource
    const url = new URL(streamUrl);
    url.searchParams.set("message", text || "Please review the uploaded files.");
    url.searchParams.set("session_id", sessionId);
    if (activeUploadId) { url.searchParams.set("upload_id", activeUploadId); setUploadId(null); }
    if (config.appId)   url.searchParams.set("app_id", config.appId);

    const es = new EventSource(url.toString());
    eventSourceRef.current = es;

    es.onmessage = (event) => {
      if (event.data === "[DONE]") {
        // Flip streaming:false on the message FIRST so renderMarkdown()
        // runs on the complete text. Use the captured assistantId from
        // this closure — not pendingIdRef which closeStream() will clear.
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, streaming: false } : m
          )
        );
        closeStream();
        return;
      }

      let payload = null;
      try { payload = JSON.parse(event.data); } catch (_) { return; }

      if (payload?.type === "error") {
        setMessages((prev) => prev.map((m) =>
          m.id === assistantId
            ? { ...m, text: `Something went wrong: ${payload.message || ""}`, streaming: false }
            : m
        ));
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
      // On network error, still flip streaming:false so whatever arrived is rendered
      setMessages((prev) =>
        prev.map((m) => m.id === assistantId ? { ...m, streaming: false } : m)
      );
      closeStream();
    };
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  }

  // ── Render ─────────────────────────────────────────────────────────────────

  const canSend = !isLoading && !isUploading && (input.trim().length > 0 || selectedFiles.length > 0);

  return (
    <div className="aisw">
      {/* FAB */}
      {!isOpen && (
        <button className="aisw-fab" onClick={() => setIsOpen(true)} aria-label="Open chat">
          <MessagesSquare size={22} />
        </button>
      )}

      {/* Panel */}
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
            <button className="aisw-icon"
              onClick={() => { setIsOpen(false); closeStream(); onClose?.(); }}
              aria-label="Close chat">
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
                      isCurrentlyStreaming={isLoading && msg.id === pendingIdRef.current}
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
              {/* Pending attachments strip */}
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