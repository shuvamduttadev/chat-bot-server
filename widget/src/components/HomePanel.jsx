import React from "react";
import { ArrowRight } from "lucide-react";

export default function HomePanel({ onStartNewConversation }) {
  return (
    <div className="aisw-home">
      <div className="aisw-home-hero">
        <div className="aisw-home-title">Hi there</div>
        <div className="aisw-home-subtitle">Ask us a question to get started!</div>
      </div>

      <button type="button" className="aisw-card aisw-card--primary" onClick={onStartNewConversation}>
        <div className="aisw-card-text">
          <div className="aisw-card-title">Send us a message</div>
          <div className="aisw-card-subtitle">We typically reply quickly</div>
        </div>
        <span className="aisw-card-icon" aria-hidden="true">
          <ArrowRight size={18} />
        </span>
      </button>
    </div>
  );
}
