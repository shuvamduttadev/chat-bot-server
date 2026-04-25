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
import {
  MessagesSquare,
  Home,
  MessageSquare,
} from "lucide-react";
import {
  createSessionId,
  DEFAULT_GREETING,
  formatBytes,
  loadStoredSessions,
  saveStoredSessions,
  loadActiveSessionId,
  saveActiveSessionId,
  copyText,
  emitWidgetEvent,
  renderMarkdown,
  splitStreamingText,
} from "./utils/chatHelpers";
import WidgetHeader from "./components/WidgetHeader";
import HomePanel from "./components/HomePanel";
import MessageListPanel from "./components/MessageListPanel";
import ChatPanel from "./components/ChatPanel";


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


// ─────────────────────────────────────────────────────────────────────────────
// Misc utils
// ─────────────────────────────────────────────────────────────────────────────

// ─────────────────────────────────────────────────────────────────────────────
// Widget
// ─────────────────────────────────────────────────────────────────────────────

export default function Widget({ config, onClose }) {
  const greetingMessage = useMemo(() => ({
    id: "greeting",
    role: "assistant",
    text: config.greeting || DEFAULT_GREETING,
    streaming: false,
  }), [config.greeting]);

  const [isOpen,        setIsOpen]        = useState(false);
  const [activeTab,     setActiveTab]     = useState("home"); // home | messages | chat
  const [sessions,      setSessions]      = useState(() => loadStoredSessions());
  const [activeSessionId, setActiveSessionId] = useState(() => loadActiveSessionId());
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

  // Refresh sessions when panel opens
  useEffect(() => {
    if (!isOpen) return;
    setSessions(loadStoredSessions());
    setActiveTab("home");
  }, [isOpen]);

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
  }, [activeTab]);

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
        emitWidgetEvent("aisw:feedback", { session_id: activeSessionId || "", messageId, feedback: nextFeedback });
      }
      return next;
    });
  }, [activeSessionId]);

  const copyAssistantMessage = useCallback((messageId, text) => {
    const trimmed = String(text ?? "").trim();
    if (!trimmed) return;

    copyText(trimmed).then(() => {
      setMessages((prev) => prev.map((m) => (
        m.id === messageId ? { ...m, copied: true } : m
      )));
      emitWidgetEvent("aisw:copy", { session_id: activeSessionId || "", messageId, chars: trimmed.length });
      setTimeout(() => {
        setMessages((prev) => prev.map((m) => (
          m.id === messageId ? { ...m, copied: false } : m
        )));
      }, 1200);
    });
  }, [activeSessionId]);

  // ── Sessions helpers ──────────────────────────────────────────────────────

  const rememberSession = useCallback((id) => {
    if (!id) return;
    setSessions((prev) => {
      const next = [id, ...prev.filter((x) => x !== id)];
      saveStoredSessions(next);
      return next;
    });
    setActiveSessionId(id);
    saveActiveSessionId(id);
  }, []);

  const forgetSession = useCallback((id) => {
    setSessions((prev) => {
      const next = prev.filter((x) => x !== id);
      saveStoredSessions(next);
      return next;
    });
    setActiveSessionId((curr) => {
      if (curr !== id) return curr;
      saveActiveSessionId("");
      return "";
    });
  }, []);

  const extractTurn = useCallback((turn) => {
    const content = Array.isArray(turn?.content) ? turn.content : [];
    const textParts = [];
    const files = [];
    for (const item of content) {
      if (item?.type === "text" && typeof item.text === "string") textParts.push(item.text);
      if (item?.type === "file_ref") {
        files.push({
          name: item.name || "file",
          ext: item.ext || "",
          size: item.size,
          stored: item.stored,
          mime: item.mime,
        });
      }
    }
    return { text: textParts.join("\n").trim(), files };
  }, []);

  const loadConversation = useCallback(async (sessionIdToLoad) => {
    if (!sessionIdToLoad) return;
    stopStream();
    setIsMenuOpen(false);
    setSelectedFiles([]);
    setInput("");
    setIsExpanded(false);

    rememberSession(sessionIdToLoad);
    setActiveTab("chat");
    setIsLoading(true);

    try {
      const res = await fetch(`${endpointBase}/api/history/${encodeURIComponent(sessionIdToLoad)}`);
      if (!res.ok) throw new Error(`Failed to load history (${res.status})`);
      const payload = await res.json();
      const turns = Array.isArray(payload?.turns) ? payload.turns : [];
      const mapped = turns.map((t, idx) => {
        const { text, files } = extractTurn(t);
        const role = t?.role === "assistant" ? "assistant" : "user";
        const ts = typeof t?.ts === "number" ? t.ts : idx;
        const id = `${role}-${sessionIdToLoad}-${ts}-${idx}`;
        const msg = { id, role, text, streaming: false };
        if (role === "user" && files.length) msg.files = files;
        return msg;
      }).filter((m) => m.text || (m.role === "user" && m.files?.length));

      setMessages(mapped.length ? mapped : [greetingMessage]);
    } catch (err) {
      setMessages([{
        id: "load-error",
        role: "assistant",
        text: `Error loading conversation: ${err.message}`,
        streaming: false,
      }]);
    } finally {
      setIsLoading(false);
    }
  }, [endpointBase, extractTurn, greetingMessage, rememberSession]);

  const startNewConversation = useCallback(() => {
    stopStream();
    setIsMenuOpen(false);
    setSelectedFiles([]);
    setInput("");
    setIsExpanded(false);
    const id = createSessionId();
    rememberSession(id);
    setMessages([greetingMessage]);
    setActiveTab("chat");
  }, [greetingMessage, rememberSession]);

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
      if (activeSessionId) {
        await fetch(`${endpointBase}/api/history/${encodeURIComponent(activeSessionId)}`, { method: "DELETE" });
        forgetSession(activeSessionId);
      }
    } catch (err) {
      console.error("Failed to delete history", err);
    }
    setActiveTab("home");
  }, [activeSessionId, endpointBase, forgetSession, greetingMessage, selectedFiles]);

  // ── Send — the core function ───────────────────────────────────────────────
  //
  // Uses fetch() + ReadableStream to POST multipart/form-data and consume
  // the SSE response line-by-line. This is the only way to send files AND
  // receive a streaming response — EventSource doesn't support POST bodies.

  async function handleSend() {
    const text     = input.trim();
    const hasFiles = selectedFiles.length > 0;
    if ((!text && !hasFiles) || isLoading) return;

    const sid = activeSessionId || createSessionId();
    if (!activeSessionId) rememberSession(sid);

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
    fd.append("session_id", sid);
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
            if (payload.session_id && typeof payload.session_id === "string") {
              rememberSession(payload.session_id);
            }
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

  const handleClose = useCallback(() => {
    setIsOpen(false);
    stopStream();
    onClose?.();
  }, [onClose]);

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
        <button
          className="aisw-fab"
          onClick={() => { setIsOpen(true); setActiveTab("home"); }}
          aria-label="Open chat"
        >
          <MessagesSquare size={22} />
        </button>
      )}

      {isOpen && (
        <div className={panelClassName} role="dialog" aria-live="polite">

          {/* Header */}
          <WidgetHeader
            activeTab={activeTab}
            config={config}
            isMenuOpen={isMenuOpen}
            menuButtonRef={menuButtonRef}
            menuRef={menuRef}
            setIsMenuOpen={setIsMenuOpen}
            handleDeleteConversation={handleDeleteConversation}
            isMobileView={isMobileView}
            isExpanded={isExpanded}
            setIsExpanded={setIsExpanded}
            handleClose={handleClose}
            setActiveTab={setActiveTab}
          />

          {/* Body */}
          <div className="aisw-content">
            {activeTab === "home" && (
              <HomePanel onStartNewConversation={startNewConversation} />
            )}

            {activeTab === "messages" && (
              <MessageListPanel sessions={sessions} loadConversation={loadConversation} />
            )}

            {activeTab === "chat" && (
              <ChatPanel
                messages={messages}
                messagesRef={messagesRef}
                selectedFiles={selectedFiles}
                handleFilesSelected={handleFilesSelected}
                removeSelectedFile={removeSelectedFile}
                textareaRef={textareaRef}
                fileInputRef={fileInputRef}
                input={input}
                setInput={setInput}
                handleKeyDown={handleKeyDown}
                openFilePicker={openFilePicker}
                isLoading={isLoading}
                canSend={canSend}
                handleSend={handleSend}
                copyAssistantMessage={copyAssistantMessage}
                setAssistantFeedback={setAssistantFeedback}
                pendingId={pendingIdRef.current}
                formatBytes={formatBytes}
              />
            )}
          </div>

          {/* Bottom nav */}
          {activeTab !== "chat" && (
            <div className="aisw-bottom-nav" role="tablist" aria-label="Navigation">
              <button
                type="button"
                className={`aisw-nav-btn${activeTab === "home" ? " is-active" : ""}`}
                aria-pressed={activeTab === "home"}
                onClick={() => { stopStream(); setActiveTab("home"); }}
              >
                <Home size={18} />
                <span>Home</span>
              </button>
              <button
                type="button"
                className={`aisw-nav-btn${activeTab === "messages" ? " is-active" : ""}`}
                aria-pressed={activeTab === "messages"}
                onClick={() => {
                  stopStream();
                  setActiveTab("messages");
                }}
              >
                <MessageSquare size={18} />
                <span>Messages</span>
              </button>
            </div>
          )}

        </div>
      )}
    </div>
  );
}
