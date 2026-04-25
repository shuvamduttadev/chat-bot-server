import React from "react";
import { ChevronRight } from "lucide-react";

export default function MessageListPanel({ sessions, loadConversation }) {
  return (
    <div className="aisw-home">
      <div className="aisw-message-list" role="list">
        {sessions.length > 0 ? (
          sessions.slice(0, 20).map((id) => (
            <button
              key={id}
              type="button"
              className="aisw-message-item"
              onClick={() => loadConversation(id)}
              role="listitem"
            >
              <div className="aisw-message-avatar">{id.slice(0, 1).toUpperCase()}</div>
              <div className="aisw-message-meta">
                <div className="aisw-message-title">Conversation {id.slice(0, 8)}</div>
                <div className="aisw-message-text">Tap to continue</div>
              </div>
              <div className="aisw-message-status">
                <span className="aisw-message-time">1h</span>
                <span className="aisw-message-dot" aria-hidden="true" />
              </div>
              <ChevronRight size={18} className="aisw-session-arrow" aria-hidden="true" />
            </button>
          ))
        ) : (
          <div className="aisw-session-empty">No conversations yet.</div>
        )}
      </div>
    </div>
  );
}
