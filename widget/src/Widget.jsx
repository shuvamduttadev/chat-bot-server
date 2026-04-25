/**
 * Widget.jsx — AI Support Chat Widget
 *
 * ARCHITECTURE CHANGES in this version
 * ──────────────────────────────────────
 * 1. UNIFIED SEND: Files and message are sent together in ONE multipart POST
 *    to /api/chat/stream. There is no separate upload step. The page never
 *    reloads because we use fetch() not a <form> submit.
 *
 * 2. FETCH + ReadableStream for SSE over POST: EventSource only supports GET
 *    and cannot carry a multipart body. We use fetch() and manually parse the
 *    SSE text/event-stream response line-by-line via a ReadableStream reader.
 *    This is exactly how ChatGPT's frontend works.
 *
 * 3. FILE DISPLAY IN CHAT: When the server confirms a file was saved it sends
 *    back a `files` array in the status event. Those file_ref objects are
 *    stored in the user turn and rendered as chips/thumbnails in the message.
 *    Images show a thumbnail from the local blob URL (available before upload).
 *    Non-images show a file-type badge.
 *
 * 4. SESSION PERSISTENCE: session_id is stored in sessionStorage so refreshing
 *    the page restores the same session. History is on the server as JSON.
 *
 * 5. STREAMING MARKDOWN: splitStreamingText() splits accumulated text into
 *    "safe" (fully terminated markdown blocks) and "unsafe" (trailing
 *    incomplete block). Safe → parsed HTML; unsafe → plain text span.
 *    On [DONE] → full final parse. Tables, code blocks, bold all stream live.
 */

import React, { useEffect, useMemo, useRef, useState, useCallback } from "react";
import DOMPurify from "dompurify";
import { marked, Renderer } from "marked";
import hljs from "highlight.js/lib/common";
import {
  Send,
  Mic,
  Paperclip,
  X,
  MessagesSquare,
  MoreVertical,
  Maximize2,
  Minimize2,
  ThumbsUp,
  ThumbsDown,
  Copy as CopyIcon,
  Check as CheckIcon,
} from "lucide-react";

// ─────────────────────────────────────────────────────────────────────────────
// Session ID — persisted in sessionStorage so page refresh keeps the session
// ─────────────────────────────────────────────────────────────────────────────

function useSessionId() {
  const ref = useRef(null);
  if (!ref.current) {
    const stored = sessionStorage.getItem("aisw_session");
    if (stored) {
      ref.current = stored;
    } else {
      const id = typeof crypto !== "undefined" && crypto.randomUUID
        ? crypto.randomUUID()
        : `sess-${Math.random().toString(36).slice(2, 10)}`;
      sessionStorage.setItem("aisw_session", id);
      ref.current = id;
    }
  }
  return ref.current;
}

// ─────────────────────────────────────────────────────────────────────────────
// Icons
// ─────────────────────────────────────────────────────────────────────────────

const COPY_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none">
  <rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
  <rect x="4" y="4" width="11" height="11" rx="2" stroke="currentColor" stroke-width="1.8"/>
</svg>`;

const TICK_ICON = `<svg viewBox="0 0 24 24" width="15" height="15" fill="none">
  <polyline points="20 6 9 17 4 12" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

function escapeAttr(value) {
  const text = String(value ?? "");
  return text
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

// ─────────────────────────────────────────────────────────────────────────────
// Marked — renderer passed as LOCAL option, never via marked.use()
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
      "<tr>" + row.map((c) =>
        `<td${c.align ? ` style="text-align:${c.align}"` : ""}>${inline(c)}</td>`
      ).join("") + "</tr>"
    ).join("");
  return `<div class="aisw-table-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
};

const MARKED_OPTS = { renderer: RENDERER, gfm: true, breaks: false, pedantic: false };

function renderMarkdown(text) {
  const raw = marked.parse(String(text ?? ""), MARKED_OPTS);
  return DOMPurify.sanitize(raw, { ADD_ATTR: ["data-language", "target", "rel", "style", "data-copy-text"] });
}

// ─────────────────────────────────────────────────────────────────────────────
// splitStreamingText — live markdown rendering during streaming
//
// Returns { safe, unsafe }:
//   safe   = fully terminated markdown blocks → parse as HTML
//   unsafe = trailing incomplete block        → render as plain text
// ─────────────────────────────────────────────────────────────────────────────

function splitStreamingText(text) {
  const lines = text.split("\n");

  // Rule 1: unclosed code fence (odd ``` count)
  const fenceCount = (text.match(/^```/gm) || []).length;
  if (fenceCount % 2 !== 0) {
    for (let i = lines.length - 1; i >= 0; i--) {
      if (lines[i].startsWith("```")) {
        return { safe: lines.slice(0, i).join("\n"), unsafe: lines.slice(i).join("\n") };
      }
    }
    return { safe: "", unsafe: text };
  }

  // Rule 2: active table (pipe lines at end not followed by blank line)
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
      safe:   lines.slice(0, tableStartLine).join("\n"),
      unsafe: lines.slice(tableStartLine).join("\n"),
    };
  }

  return { safe: text, unsafe: "" };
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

const IMAGE_EXTS = new Set(["jpg", "jpeg", "png", "gif", "webp"]);

// ─────────────────────────────────────────────────────────────────────────────
// FileChip — renders a single file attachment in the chat bubble
// ─────────────────────────────────────────────────────────────────────────────

function FileChip({ file }) {
  const isImage = IMAGE_EXTS.has((file.ext || "").toLowerCase());
  return (
    <div className="aisw-attach-chip">
      {isImage && file.previewUrl ? (
        <img src={file.previewUrl} alt={file.name} className="aisw-attach-img" />
      ) : (
        <div className="aisw-attach-icon">{(file.ext || "file").toUpperCase()}</div>
      )}
      <div className="aisw-attach-info">
        <span className="aisw-attach-name">{file.name}</span>
        {file.size != null && (
          <span className="aisw-attach-size">{formatBytes(file.size)}</span>
        )}
      </div>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// AssistantBubble — live streaming markdown render
// ─────────────────────────────────────────────────────────────────────────────

const AssistantBubble = React.memo(function AssistantBubble({ msg, isPending }) {
  if (isPending && !msg.text?.trim()) {
    return (
      <div className="aisw-typing-bubble">
        <span className="aisw-dot"/><span className="aisw-dot"/><span className="aisw-dot"/>
        <span className="aisw-typing-text">Typing…</span>
      </div>
    );
  }

  // Stream finished — one clean full parse
  if (!msg.streaming) {
    return (
      <div className="aisw-markdown"
        dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.text || "") }}
      />
    );
  }

  // Streaming — split safe/unsafe
  const { safe, unsafe } = splitStreamingText(msg.text || "");
  return (
    <div className="aisw-markdown">
      {safe  && <div dangerouslySetInnerHTML={{ __html: renderMarkdown(safe) }} />}
      {unsafe && <span className="aisw-streaming-tail">{unsafe}</span>}
    </div>
  );
});

// ─────────────────────────────────────────────────────────────────────────────
// Clipboard helpers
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

function emitWidgetEvent(type, detail) {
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

// ─────────────────────────────────────────────────────────────────────────────
// Widget
// ─────────────────────────────────────────────────────────────────────────────

export default function Widget({ config, onClose }) {
  const sessionId = useSessionId();

  const greetingMessage = useMemo(() => ({
    id: "greeting",
    role: "assistant",
    text: config.greeting || DEFAULT_GREETING,
    streaming: false,
  }), [config.greeting]);

  const [isOpen,        setIsOpen]        = useState(false);
  const [isLoading,     setIsLoading]     = useState(false);
  const [input,         setInput]         = useState("");
  const [selectedFiles, setSelectedFiles] = useState([]);  // pending (not yet sent)
  const [messages, setMessages] = useState(() => [greetingMessage]);
  const [isExpanded, setIsExpanded] = useState(false);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isMobileView, setIsMobileView] = useState(false);

  const menuRef = useRef(null);
  const menuButtonRef = useRef(null);

  const pendingIdRef   = useRef(null);
  const abortRef       = useRef(null);   // AbortController for fetch stream
  const messagesRef    = useRef(null);
  const prevMessagesRef = useRef([]);
  const textareaRef    = useRef(null);
  const fileInputRef   = useRef(null);

  // ── URL ────────────────────────────────────────────────────────────────────

  const endpointBase = useMemo(() => {
    const normalized = (config.endpoint || "http://localhost:8000").replace(/\/$/, "");
    return normalized.replace(/\/api\/chat\/stream$/, "");
  }, [config.endpoint]);

  const streamUrl = useMemo(() => `${endpointBase}/api/chat/stream`, [endpointBase]);

  // ── Auto-scroll ────────────────────────────────────────────────────────────

  useEffect(() => {
    const prevMessages = prevMessagesRef.current;
    const lastMessage = messages[messages.length - 1];
    const prevLastMessage = prevMessages[prevMessages.length - 1];

    const shouldScroll = (() => {
      if (!messagesRef.current) return false;
      if (messages.length !== prevMessages.length) return true;
      if (!lastMessage) return false;
      if (!prevLastMessage) return true;
      if (lastMessage.id !== prevLastMessage.id) return true;
      if (lastMessage.streaming && lastMessage.text !== prevLastMessage.text) return true;
      if (prevLastMessage.streaming && !lastMessage.streaming) return true;
      return false;
    })();

    if (shouldScroll) {
      messagesRef.current.scrollTop = messagesRef.current.scrollHeight;
    }

    prevMessagesRef.current = messages;
  }, [messages]);

  // Abort fetch on unmount
  useEffect(() => () => abortRef.current?.abort(), []);

  // ── Copy-button delegation ─────────────────────────────────────────────────

  useEffect(() => {
    const container = messagesRef.current;
    if (!container) return;
    const handle = (e) => {
      const btn  = e.target.closest(".aisw-copy");
      if (!btn) return;
      const code = btn.closest(".aisw-codeblock")?.querySelector("code");
      const text = btn.dataset.copyText ?? code?.textContent ?? "";
      if (!text) return;
      copyText(text).then(() => {
        btn.setAttribute("data-copied", "true");
        btn.innerHTML = TICK_ICON;
        setTimeout(() => { btn.removeAttribute("data-copied"); btn.innerHTML = COPY_ICON; }, 1200);
      });
    };
    container.addEventListener("click", handle);
    return () => container.removeEventListener("click", handle);
  }, []);

  useEffect(() => {
    if (!isMenuOpen) return undefined;
    const handle = (event) => {
      const target = event.target;
      if (menuRef.current?.contains(target) || menuButtonRef.current?.contains(target)) {
        return;
      }
      setIsMenuOpen(false);
    };
    document.addEventListener("mousedown", handle);
    document.addEventListener("touchstart", handle);
    return () => {
      document.removeEventListener("mousedown", handle);
      document.removeEventListener("touchstart", handle);
    };
  }, [isMenuOpen]);

  useEffect(() => {
    if (!isOpen && isMenuOpen) {
      setIsMenuOpen(false);
    }
  }, [isOpen, isMenuOpen]);

  // ── Assistant message actions (copy / like / dislike) ──────────────────────

  const setAssistantFeedback = useCallback((messageId, value) => {
    setMessages((prev) => {
      let nextFeedback = value;
      let found = false;
      const next = prev.map((m) => {
        if (m.id !== messageId) return m;
        found = true;
        nextFeedback = m.feedback === value ? null : value;
        return { ...m, feedback: nextFeedback };
      });
      if (found) {
        emitWidgetEvent("aisw:feedback", { sessionId, messageId, feedback: nextFeedback });
      }
      return next;
    });
  }, [sessionId]);

  const copyAssistantMessage = useCallback((messageId, text) => {
    const trimmed = String(text ?? "").trim();
    if (!trimmed) return;

    copyText(trimmed).then(() => {
      setMessages((prev) => prev.map((m) => (
        m.id === messageId ? { ...m, copied: true } : m
      )));
      emitWidgetEvent("aisw:copy", { sessionId, messageId, chars: trimmed.length });
      setTimeout(() => {
        setMessages((prev) => prev.map((m) => (
          m.id === messageId ? { ...m, copied: false } : m
        )));
      }, 1200);
    });
  }, [sessionId]);

  // ── Textarea auto-resize ───────────────────────────────────────────────────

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

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return undefined;
    }
    const mm = window.matchMedia("(max-width: 640px)");
    const handle = () => setIsMobileView(mm.matches);
    handle();
    mm.addEventListener("change", handle);
    return () => mm.removeEventListener("change", handle);
  }, []);

  useEffect(() => {
    if (isMobileView && isExpanded) {
      setIsExpanded(false);
    }
  }, [isMobileView, isExpanded]);

  // ── File selection ─────────────────────────────────────────────────────────

  const openFilePicker = () => fileInputRef.current?.click();

  const handleFilesSelected = (e) => {
    const allowed = new Set(["jpg","jpeg","png","gif","webp","pdf","doc","docx","xls","xlsx","csv","txt"]);
    const additions = Array.from(e.target.files || []).flatMap((file) => {
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!allowed.has(ext)) return [];
      const isImage = file.type.startsWith("image/");
      return [{
        id:         `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        file,
        name:       file.name,
        size:       file.size,
        ext,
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

  // ── Stream abort ───────────────────────────────────────────────────────────

  function stopStream() {
    abortRef.current?.abort();
    abortRef.current = null;
    const pid = pendingIdRef.current;
    if (pid) {
      // flip streaming:false so final text is parsed as markdown
      setMessages((prev) =>
        prev.map((m) => m.id === pid ? { ...m, streaming: false } : m)
      );
      pendingIdRef.current = null;
    }
    setIsLoading(false);
  }

  const handleDeleteConversation = useCallback(async () => {
    setIsMenuOpen(false);
    stopStream();
    selectedFiles.forEach((item) => {
      if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
    });
    setSelectedFiles([]);
    setInput("");
    setMessages([greetingMessage]);
    setIsExpanded(false);
    try {
      await fetch(`${endpointBase}/api/history/${sessionId}`, { method: "DELETE" });
    } catch (err) {
      console.error("Failed to delete history", err);
    }
  }, [endpointBase, greetingMessage, selectedFiles, sessionId]);

  // ── Send — the core function ───────────────────────────────────────────────
  //
  // Uses fetch() + ReadableStream to POST multipart/form-data and consume
  // the SSE response line-by-line. This is the only way to send files AND
  // receive a streaming response — EventSource doesn't support POST bodies.

  async function handleSend() {
    const text     = input.trim();
    const hasFiles = selectedFiles.length > 0;
    if ((!text && !hasFiles) || isLoading) return;

    const filesToSend = [...selectedFiles];
    setInput("");
    setSelectedFiles([]);

    // ── Show user text bubble ────────────────────────────────────────────────
    if (text) {
      setMessages((p) => [...p, {
        id: `user-${Date.now()}`, role: "user", text,
      }]);
    }

    // ── Show pending file chips immediately (blob URLs available before upload)
    const pendingFileId = hasFiles ? `files-${Date.now()}` : null;
    if (hasFiles) {
      setMessages((p) => [...p, {
        id:    pendingFileId,
        role:  "user",
        text:  "",
        files: filesToSend.map((f) => ({
          name:       f.name,
          ext:        f.ext,
          size:       f.size,
          previewUrl: f.previewUrl,
          pending:    true,   // mark as not-yet-confirmed by server
        })),
      }]);
    }

    // ── Create empty streaming assistant bubble ──────────────────────────────
    const assistantId = `assistant-${Date.now()}`;
    pendingIdRef.current = assistantId;
    setMessages((p) => [...p, {
      id: assistantId, role: "assistant", text: "", streaming: true,
    }]);
    setIsLoading(true);

    // ── Build multipart form ─────────────────────────────────────────────────
    const fd = new FormData();
    fd.append("message", text || "Please review the attached files and respond.");
    fd.append("session_id", sessionId);
    if (config.appId) fd.append("app_id", config.appId);
    filesToSend.forEach((item) => fd.append("files", item.file, item.name));

    // ── Fetch SSE stream ─────────────────────────────────────────────────────
    const controller = new AbortController();
    abortRef.current = controller;

    let buffer = "";

    try {
      const res = await fetch(streamUrl, {
        method: "POST",
        body:   fd,
        signal: controller.signal,
        // Do NOT set Content-Type — browser sets it with boundary automatically
      });

      if (!res.ok) {
        throw new Error(`Server error ${res.status}: ${await res.text()}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();

      // Read SSE line by line
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop(); // keep incomplete last line

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const raw = line.slice(6).trim();
          if (raw === "[DONE]") {
            // Full text received — flip streaming off for final markdown parse
            setMessages((prev) =>
              prev.map((m) => m.id === assistantId ? { ...m, streaming: false } : m)
            );
            stopStream();
            return;
          }

          let payload;
          try { payload = JSON.parse(raw); } catch (_) { continue; }

          if (payload.type === "status") {
            // Server confirmed files were saved — replace pending chips with
            // confirmed file_refs that include the server-assigned stored name
            if (payload.files?.length && pendingFileId) {
              const confirmedFiles = payload.files.map((f, i) => ({
                ...f,
                // Keep local blob preview URL for images
                previewUrl: filesToSend[i]?.previewUrl || "",
              }));
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === pendingFileId
                    ? { ...m, files: confirmedFiles, pending: false }
                    : m
                )
              );
            }
          }

          else if (payload.type === "delta" && payload.delta) {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, text: m.text + payload.delta }
                  : m
              )
            );
          }

          else if (payload.type === "error") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, text: `Error: ${payload.message || "Something went wrong"}`, streaming: false }
                  : m
              )
            );
            stopStream();
            return;
          }
        }
      }
    } catch (err) {
      if (err.name === "AbortError") return; // user cancelled
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { ...m, text: `Connection error: ${err.message}`, streaming: false }
            : m
        )
      );
    } finally {
      // Ensure loading state is always cleared
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId && m.streaming ? { ...m, streaming: false } : m
        )
      );
      pendingIdRef.current = null;
      setIsLoading(false);
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  };

  const canSend = !isLoading && (input.trim().length > 0 || selectedFiles.length > 0);

  const panelClassName = [
    "aisw-panel",
    isExpanded ? "aisw-panel--expanded" : "",
    isMobileView ? "aisw-panel--fullscreen" : "",
  ].filter(Boolean).join(" ");

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="aisw">
      {/* FAB */}
      {!isOpen && (
        <button className="aisw-fab" onClick={() => setIsOpen(true)} aria-label="Open chat">
          <MessagesSquare size={22} />
        </button>
      )}

      {isOpen && (
        <div className={panelClassName} role="dialog" aria-live="polite">

          {/* Header */}
          <div className="aisw-header">
            <div>
              <div className="aisw-title">{config.title}</div>
              <div className="aisw-meta">
                <span className="aisw-subtitle">{config.subtitle}</span>
                {/* {isLoading && (
                  <span className="aisw-typing-inline">
                    <span className="aisw-dot"/><span className="aisw-dot"/><span className="aisw-dot"/>
                    <span className="aisw-typing-text">Typing…</span>
                  </span>
                )} */}
              </div>
            </div>
            <div className="aisw-header-actions">
              <button className="aisw-icon aisw-menu-btn" type="button"
                ref={menuButtonRef}
                aria-label="More actions"
                aria-expanded={isMenuOpen}
                onClick={() => setIsMenuOpen((prev) => !prev)}>
                <MoreVertical size={16} />
              </button>
              {isMenuOpen && (
                <div className="aisw-menu" ref={menuRef} role="menu">
                  <button type="button" className="aisw-menu-item"
                    onClick={handleDeleteConversation}>
                    Delete conversation
                  </button>
                </div>
              )}
              {!isMobileView && (
                <button className="aisw-icon aisw-expand-btn" type="button"
                  aria-label={isExpanded ? "Collapse chat width" : "Expand chat width"}
                  aria-pressed={isExpanded}
                  onClick={() => setIsExpanded((prev) => !prev)}>
                  {isExpanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
                </button>
              )}
              <button className="aisw-icon" aria-label="Close chat"
                onClick={() => { setIsOpen(false); stopStream(); onClose?.(); }}>
                <X size={16} />
              </button>
            </div>
          </div>

          {/* Messages */}
          <div className="aisw-messages" ref={messagesRef}>
            {messages.map((msg) => (
              <div key={msg.id} className={`aisw-bubble ${msg.role}`}>

                {/* File chips inside user bubble */}
                {msg.files?.length > 0 && (
                  <div className={`aisw-file-chips${msg.text ? " aisw-file-chips--with-text" : ""}`}>
                    {msg.files.map((f, i) => (
                      <FileChip key={`${msg.id}-${i}`} file={f} />
                    ))}
                  </div>
                )}

                {/* Text content */}
                {msg.role === "assistant" ? (
                  <>
                    <AssistantBubble
                      msg={msg}
                      isPending={isLoading && msg.id === pendingIdRef.current}
                    />
                    {msg.id !== "greeting" && !msg.streaming && msg.text?.trim() && (
                      <div className="aisw-bubble-actions" aria-label="Message actions">
                        <button
                          type="button"
                          className="aisw-bubble-action aisw-bubble-action--copy"
                          aria-label="Copy response"
                          data-copied={msg.copied ? "true" : "false"}
                          onClick={() => copyAssistantMessage(msg.id, msg.text)}
                        >
                          {msg.copied ? <CheckIcon size={16} /> : <CopyIcon size={16} />}
                        </button>
                        <button
                          type="button"
                          className="aisw-bubble-action"
                          aria-label="Like response"
                          aria-pressed={msg.feedback === "like"}
                          onClick={() => setAssistantFeedback(msg.id, "like")}
                        >
                          <ThumbsUp size={16} />
                        </button>
                        <button
                          type="button"
                          className="aisw-bubble-action"
                          aria-label="Dislike response"
                          aria-pressed={msg.feedback === "dislike"}
                          onClick={() => setAssistantFeedback(msg.id, "dislike")}
                        >
                          <ThumbsDown size={16} />
                        </button>
                      </div>
                    )}
                  </>
                ) : (
                  msg.text && <span>{msg.text}</span>
                )}
              </div>
            ))}
          </div>

          {/* Input */}
          <div className="aisw-input">
            <div className="aisw-input-shell">

              {/* Pending file previews inside input box */}
              {selectedFiles.length > 0 && (
                <div className="aisw-attachments">
                  {selectedFiles.map((item) => (
                    <div key={item.id} className="aisw-attachment">
                      {item.previewUrl ? (
                        <img src={item.previewUrl} alt={item.name} className="aisw-attachment-thumb" />
                      ) : (
                        <div className="aisw-attachment-icon">{item.ext?.toUpperCase() || "FILE"}</div>
                      )}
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
                disabled={isLoading}
              />

              <div className="aisw-input-row">
                <div className="aisw-tools"><span className="aisw-tool-spacer" /></div>
                <div className="aisw-actions">
                  <input ref={fileInputRef} type="file" multiple className="aisw-file-input"
                    accept="image/*,application/pdf,.doc,.docx,.xls,.xlsx,.csv,.txt"
                    onChange={handleFilesSelected} disabled={isLoading} />
                  <button className="aisw-icon" type="button" aria-label="Attach file"
                    onClick={openFilePicker} disabled={isLoading}>
                    <Paperclip size={15} />
                  </button>
                  <button className="aisw-icon" type="button" aria-label="Voice input"
                    disabled={isLoading}>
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
