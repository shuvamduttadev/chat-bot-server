import React, { useEffect, useMemo, useRef, useState } from "react";
import DOMPurify from "dompurify";
import { marked } from "marked";
import hljs from "highlight.js/lib/common";
import { Send, Mic, Paperclip, X, MessagesSquare } from "lucide-react";

// ─── Stable session ID ───────────────────────────────────────────────────────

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

// ─── Markdown ─────────────────────────────────────────────────────────────────

const DEFAULT_GREETING = "Hello! How can I help you today?";

// ── SVG icons inlined as strings (used inside dangerouslySetInnerHTML) ────────
const COPY_ICON_SVG = `<svg class="aisw-copy-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
  <rect x="4" y="4" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
</svg>`;

const TICK_ICON_SVG = `<svg class="aisw-tick-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" xmlns="http://www.w3.org/2000/svg">
  <polyline points="20 6 9 17 4 12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

// ── Custom renderer ───────────────────────────────────────────────────────────
// IMPORTANT: In marked v9+, the renderer pipeline calls:
//   table() -> tablerow() -> tablecell()
// We must override tablecell() (not table()) and use this.parser.parseInline()
// to get proper inline HTML (bold, code, links) inside table cells.

const renderer = new marked.Renderer();

// Code blocks — highlight.js syntax highlighting + icon-only copy button
// marked v9+ passes a token object: { type, raw, lang, text }
renderer.code = function (token) {
  const rawText = typeof token === "object" && token !== null
    ? String(token.text ?? "")
    : String(token ?? "");
  const rawLang = typeof token === "object" && token !== null
    ? String(token.lang ?? "")
    : "";

  const safeLang = rawLang.split(/\s/)[0].replace(/[^a-z0-9_+.-]/gi, "");
  let highlighted = "";
  let language = "text";

  if (safeLang && hljs.getLanguage(safeLang)) {
    highlighted = hljs.highlight(rawText, {
      language: safeLang,
      ignoreIllegals: true,
    }).value;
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
    <button class="aisw-copy" type="button" aria-label="Copy code">
      ${COPY_ICON_SVG}
    </button>
  </div>
  <pre><code class="hljs language-${label}">${highlighted}</code></pre>
</div>`;
};

// Links — open in new tab
// marked v9+ passes token object: { type, raw, href, title, text, tokens }
renderer.link = function (token) {
  const href = String(token?.href ?? "");
  const title = token?.title ? ` title="${token.title}"` : "";
  // Use this.parser.parseInline to correctly render nested inline markdown
  const content = this.parser.parseInline(token?.tokens ?? []);
  return `<a href="${href}" target="_blank" rel="noopener noreferrer"${title}>${content}</a>`;
};

// Table cells — THE key fix.
// marked calls tablecell() for every <th> and <td>. We use this.parser.parseInline()
// so bold / em / code / links inside cells are rendered as proper HTML.
// token: { text, tokens, header, align }
renderer.tablecell = function (token) {
  const tag = token.header ? "th" : "td";
  const align = token.align ? ` style="text-align:${token.align}"` : "";
  // parseInline walks the tokens array and returns rendered HTML
  const body = this.parser.parseInline(token.tokens ?? []);
  return `<${tag}${align}>${body}</${tag}>\n`;
};

// Wrap the whole table in a scrollable div
renderer.table = function (token) {
  // Let the default pipeline build header + rows via tablerow/tablecell
  // We only wrap the output — call super via Renderer prototype
  const header = this.tablerow({ text: token.header.map((cell) => this.tablecell(cell)).join("") });
  const body = token.rows
    .map((row) => this.tablerow({ text: row.map((cell) => this.tablecell(cell)).join("") }))
    .join("");
  return `<div class="aisw-table-wrap"><table><thead>${header}</thead><tbody>${body}</tbody></table></div>`;
};

// gfm: true enables tables, strikethrough, task lists, autolinks
marked.use({ renderer, gfm: true, breaks: true, pedantic: false });

function renderMarkdown(text) {
  const raw = marked.parse(String(text ?? ""));
  return DOMPurify.sanitize(raw, {
    ADD_ATTR: ["data-language", "target", "rel"],
  });
}

// ─── Copy helpers (shadow-DOM safe) ──────────────────────────────────────────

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

// ─── Widget component ────────────────────────────────────────────────────────

export default function Widget({ config, onClose }) {
  const sessionId = useStableId();
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [input, setInput] = useState("");
  const [pendingId, setPendingId] = useState(null);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadId, setUploadId] = useState(null);
  const [messages, setMessages] = useState([
    {
      id: "greeting",
      role: "assistant",
      text: config.greeting || DEFAULT_GREETING,
    },
  ]);

  const messagesRef = useRef(null);
  const eventSourceRef = useRef(null);
  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);

  // Build stream URL once
  const streamUrl = useMemo(() => {
    const raw = config.endpoint || "http://localhost:8000";
    const normalized = raw.replace(/\/$/, "");
    return normalized.includes("/api/chat/stream")
      ? normalized
      : `${normalized}/api/chat/stream`;
  }, [config.endpoint]);

  // Upload URL
  const uploadUrl = useMemo(() => {
    const rawEndpoint = config.endpoint || window.location.origin;
    const normalized = rawEndpoint.replace(/\/$/, "");
    const base = normalized.replace(/\/api\/chat\/stream$/, "");
    const fallback = `${base}/api/upload`;
    const raw = config.uploadEndpoint || fallback;
    try {
      return new URL(raw, window.location.href).toString();
    } catch (_) {
      return raw;
    }
  }, [config.endpoint, config.uploadEndpoint]);

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (messagesRef.current) {
      messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
    }
  }, [messages]);

  // Clean up EventSource on unmount
  useEffect(() => {
    return () => { if (eventSourceRef.current) eventSourceRef.current.close(); };
  }, []);

  // Copy-button delegation — icon-only, swaps to tick on success
  useEffect(() => {
    const container = messagesRef.current;
    if (!container) return;

    function handleCopy(event) {
      const btn = event.target.closest(".aisw-copy");
      if (!btn) return;
      const block = btn.closest(".aisw-codeblock");
      const code = block?.querySelector("code");
      if (!code) return;

      copyText(code.textContent || "").then(() => {
        // Swap copy icon → tick icon
        btn.setAttribute("data-copied", "true");
        btn.innerHTML = TICK_ICON_SVG;
        setTimeout(() => {
          btn.removeAttribute("data-copied");
          btn.innerHTML = COPY_ICON_SVG;
        }, 1200);
      });
    }

    container.addEventListener("click", handleCopy);
    return () => container.removeEventListener("click", handleCopy);
  }, []);

  // Resize textarea up to 6 lines
  useEffect(() => { resizeTextarea(); }, [input]);
  useEffect(() => { resizeTextarea(); }, []);

  function resizeTextarea() {
    const textarea = textareaRef.current;
    if (!textarea) return;
    const LINE_HEIGHT = 20;
    const MAX_LINES = 6;
    const maxH = LINE_HEIGHT * MAX_LINES;
    textarea.style.height = "auto";
    textarea.style.overflowY = "hidden";
    const scrollH = textarea.scrollHeight;
    if (scrollH <= maxH) {
      textarea.style.height = `${scrollH}px`;
      textarea.style.overflowY = "hidden";
    } else {
      textarea.style.height = `${maxH}px`;
      textarea.style.overflowY = "auto";
    }
  }

  function formatBytes(bytes) {
    if (!bytes && bytes !== 0) return "";
    const units = ["B", "KB", "MB", "GB"];
    let size = bytes;
    let unitIndex = 0;
    while (size >= 1024 && unitIndex < units.length - 1) {
      size /= 1024;
      unitIndex += 1;
    }
    return `${size.toFixed(size >= 10 || unitIndex === 0 ? 0 : 1)} ${units[unitIndex]}`;
  }

  function openFilePicker() { fileInputRef.current?.click(); }

  function handleFilesSelected(event) {
    const files = Array.from(event.target.files || []);
    if (!files.length) return;
    const allowedExts = ["jpg","jpeg","png","gif","webp","pdf","doc","docx","xls","xlsx","csv"];
    const additions = [];
    files.forEach((file) => {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!allowedExts.includes(ext)) return;
      const isImage = file.type.startsWith("image/");
      additions.push({
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        file,
        name: file.name,
        size: file.size,
        ext,
        isImage,
        previewUrl: isImage ? URL.createObjectURL(file) : "",
      });
    });
    if (additions.length) setSelectedFiles((prev) => [...prev, ...additions]);
    event.target.value = "";
  }

  function removeSelectedFile(id) {
    setSelectedFiles((prev) => {
      const target = prev.find((item) => item.id === id);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((item) => item.id !== id);
    });
  }

  async function uploadSelectedFiles() {
    if (!selectedFiles.length) return { uploaded: [] };
    const formData = new FormData();
    selectedFiles.forEach((item) => formData.append("files[]", item.file));
    setIsUploading(true);
    try {
      const res = await fetch(uploadUrl, { method: "POST", body: formData });
      if (!res.ok) throw new Error(`Upload failed (${res.status})`);
      const data = await res.json().catch(() => ({}));
      if (!data || data.success === false) throw new Error(data.error || "Upload failed");
      if (data.upload_id) setUploadId(data.upload_id);
      return data;
    } finally {
      setIsUploading(false);
    }
  }

  // ── Stream helpers ──────────────────────────────────────────────────────────

  function closeStream() {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    setMessages((prev) =>
      prev.filter((msg) => msg.id !== pendingId || msg.text.trim().length > 0)
    );
    setPendingId(null);
    setIsLoading(false);
  }

  // ── Chat actions ────────────────────────────────────────────────────────────

  function openChat() { setIsOpen(true); }

  function closeChat() {
    setIsOpen(false);
    closeStream();
    if (onClose) onClose();
  }

  async function handleSend() {
    const text = input.trim();
    const hasFiles = selectedFiles.length > 0;
    const effectiveText = text || "Please review the uploaded files and respond.";
    if ((!text && !hasFiles) || isLoading || isUploading) return;

    setInput("");

    if (text) {
      setMessages((prev) => [
        ...prev,
        { id: `user-${Date.now()}`, role: "user", text },
      ]);
    }

    let uploadedSummary = "";
    if (hasFiles) {
      try {
        const uploadResult = await uploadSelectedFiles();
        const names =
          uploadResult?.uploaded
            ?.map((f) => f.original || f.name || f.file)
            .filter(Boolean) || selectedFiles.map((item) => item.name);
        uploadedSummary = names.length ? `Uploaded: ${names.join(", ")}` : "Uploaded files.";
      } catch (err) {
        setMessages((prev) => [
          ...prev,
          { id: `upload-error-${Date.now()}`, role: "assistant", text: err?.message || "Upload failed." },
        ]);
      } finally {
        setSelectedFiles([]);
      }
    }

    if (uploadedSummary) {
      setMessages((prev) => [
        ...prev,
        { id: `upload-${Date.now()}`, role: "user", text: uploadedSummary },
      ]);
    }

    const assistantId = `assistant-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: assistantId, role: "assistant", text: "" },
    ]);
    setPendingId(assistantId);
    closeStream();
    setIsLoading(true);

    const url = new URL(streamUrl);
    url.searchParams.set("message", effectiveText);
    if (uploadId) {
      url.searchParams.set("upload_id", uploadId);
      setUploadId(null);
    }
    url.searchParams.set("session_id", sessionId);
    if (config.appId) url.searchParams.set("app_id", config.appId);

    const es = new EventSource(url.toString());
    eventSourceRef.current = es;

    es.onmessage = (event) => {
      if (event.data === "[DONE]") { closeStream(); return; }
      let payload = null;
      try { payload = JSON.parse(event.data); } catch (_) { return; }
      if (payload?.type === "delta" && payload.delta) {
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantId
              ? { ...msg, text: msg.text + payload.delta }
              : msg
          )
        );
      }
    };

    es.onerror = () => closeStream();
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  }

  // ── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="aisw">
      {/* FAB launcher */}
      {!isOpen && (
        <button className="aisw-fab" onClick={openChat} aria-label="Open chat">
          <MessagesSquare size={22} />
        </button>
      )}

      {/* Chat panel */}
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
                    <span className="aisw-dot" />
                    <span className="aisw-dot" />
                    <span className="aisw-dot" />
                    <span className="aisw-typing-text">Typing…</span>
                  </span>
                )}
              </div>
            </div>
            <button className="aisw-icon" onClick={closeChat} aria-label="Close chat">
              <X size={16} />
            </button>
          </div>

          {/* Messages */}
          <div className="aisw-messages" ref={messagesRef}>
            {messages.map((msg) => {
              const isPendingTyping =
                msg.role === "assistant" &&
                msg.id === pendingId &&
                isLoading &&
                msg.text.trim().length === 0;

              return (
                <div key={msg.id} className={`aisw-bubble ${msg.role}`}>
                  {isPendingTyping ? (
                    <div className="aisw-typing-bubble">
                      <span className="aisw-dot" />
                      <span className="aisw-dot" />
                      <span className="aisw-dot" />
                      <span className="aisw-typing-text">Typing…</span>
                    </div>
                  ) : msg.role === "assistant" ? (
                    <div
                      className="aisw-markdown"
                      dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.text) }}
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
                      {item.isImage ? (
                        <img src={item.previewUrl} alt={item.name} className="aisw-attachment-thumb" />
                      ) : (
                        <div className="aisw-attachment-icon">
                          {item.ext?.toUpperCase() || "FILE"}
                        </div>
                      )}
                      <div className="aisw-attachment-meta">
                        <div className="aisw-attachment-name">{item.name}</div>
                        <div className="aisw-attachment-size">{formatBytes(item.size)}</div>
                      </div>
                      <button
                        type="button"
                        className="aisw-attachment-remove"
                        onClick={() => removeSelectedFile(item.id)}
                        aria-label={`Remove ${item.name}`}
                      >
                        <X size={12} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <textarea
                ref={textareaRef}
                className="aisw-textarea"
                rows={1}
                placeholder="Message…"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                disabled={isLoading || isUploading}
              />
              <div className="aisw-input-row">
                <div className="aisw-tools">
                  <span className="aisw-tool-spacer" />
                </div>
                <div className="aisw-actions">
                  <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    className="aisw-file-input"
                    accept="image/*,application/pdf,.doc,.docx,.xls,.xlsx,.csv"
                    onChange={handleFilesSelected}
                    disabled={isLoading || isUploading}
                  />
                  <button
                    disabled={isLoading || isUploading}
                    className="aisw-icon"
                    type="button"
                    aria-label="Attach file"
                    onClick={openFilePicker}
                  >
                    <Paperclip size={15} />
                  </button>
                  <button
                    disabled={isLoading || isUploading}
                    className="aisw-icon"
                    type="button"
                    aria-label="Voice input"
                  >
                    <Mic size={15} />
                  </button>
                  <button
                    className="aisw-icon aisw-send-btn"
                    onClick={handleSend}
                    disabled={isLoading || isUploading || (!input.trim() && selectedFiles.length === 0)}
                    aria-label="Send message"
                  >
                    {isLoading ? (
                      <span className="aisw-spinner" aria-hidden="true" />
                    ) : (
                      <Send size={15} />
                    )}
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