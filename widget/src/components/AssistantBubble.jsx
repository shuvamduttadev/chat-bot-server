import React from "react";
import { renderMarkdown, splitStreamingText } from "../utils/chatHelpers";

const AssistantBubble = React.memo(function AssistantBubble({ msg, isPending }) {
  if (isPending && !msg.text?.trim()) {
    return (
      <div className="aisw-typing-bubble">
        <span className="aisw-dot" />
        <span className="aisw-dot" />
        <span className="aisw-dot" />
        <span className="aisw-typing-text">Typing…</span>
      </div>
    );
  }

  if (!msg.streaming) {
    return (
      <div className="aisw-markdown"
        dangerouslySetInnerHTML={{ __html: renderMarkdown(msg.text || "") }}
      />
    );
  }

  const { safe, unsafe } = splitStreamingText(msg.text || "");
  return (
    <div className="aisw-markdown">
      {safe && <div dangerouslySetInnerHTML={{ __html: renderMarkdown(safe) }} />}
      {unsafe && <span className="aisw-streaming-tail">{unsafe}</span>}
    </div>
  );
});

export default AssistantBubble;
