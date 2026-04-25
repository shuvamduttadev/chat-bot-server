import React from "react";
import { Paperclip, Mic, Send, X, ThumbsUp, ThumbsDown, Copy as CopyIcon, Check as CheckIcon } from "lucide-react";
import FileChip from "./FileChip";
import AssistantBubble from "./AssistantBubble";

export default function ChatPanel({
  messages,
  messagesRef,
  selectedFiles,
  handleFilesSelected,
  removeSelectedFile,
  textareaRef,
  fileInputRef,
  setInput,
  input,
  handleKeyDown,
  openFilePicker,
  isLoading,
  canSend,
  handleSend,
  copyAssistantMessage,
  setAssistantFeedback,
  pendingId,
  formatBytes,
}) {
  return (
    <div className="aisw-chat">
      <div className="aisw-messages" ref={messagesRef}>
        {messages.map((msg) => (
          <div key={msg.id} className={`aisw-bubble ${msg.role}`}>
            {msg.files?.length > 0 && (
              <div className={`aisw-file-chips${msg.text ? " aisw-file-chips--with-text" : ""}`}>
                {msg.files.map((f, i) => (
                  <FileChip key={`${msg.id}-${i}`} file={f} />
                ))}
              </div>
            )}
            {msg.role === "assistant" ? (
              <>
                <AssistantBubble msg={msg} isPending={isLoading && msg.id === pendingId} />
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

      <div className="aisw-input">
        <div className="aisw-input-shell">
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
            disabled={isLoading}
          />

          <div className="aisw-input-row">
            <div className="aisw-tools"><span className="aisw-tool-spacer" /></div>
            <div className="aisw-actions">
              <input
                ref={fileInputRef}
                type="file"
                multiple
                className="aisw-file-input"
                accept="image/*,application/pdf,.doc,.docx,.xls,.xlsx,.csv,.txt"
                onChange={handleFilesSelected}
                disabled={isLoading}
              />
              <button
                className="aisw-icon"
                type="button"
                aria-label="Attach file"
                onClick={openFilePicker}
                disabled={isLoading}
              >
                <Paperclip size={15} />
              </button>
              <button className="aisw-icon" type="button" aria-label="Voice input" disabled={isLoading}>
                <Mic size={15} />
              </button>
              <button
                className="aisw-icon aisw-send-btn"
                onClick={handleSend}
                disabled={!canSend}
                aria-label="Send message"
              >
                {isLoading ? <span className="aisw-spinner" aria-hidden="true" /> : <Send size={15} />}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
