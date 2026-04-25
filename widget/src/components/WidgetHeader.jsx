import React from "react";
import { X, ArrowLeft, MoreVertical, Maximize2, Minimize2 } from "lucide-react";

export default function WidgetHeader({
  activeTab,
  config,
  isMenuOpen,
  menuButtonRef,
  menuRef,
  setIsMenuOpen,
  handleDeleteConversation,
  isMobileView,
  isExpanded,
  setIsExpanded,
  handleClose,
  setActiveTab,
}) {
  return (
    <div className={`aisw-header${activeTab !== "chat" ? " aisw-header--white" : ""}`}>
      <div className="aisw-header-left">
        {activeTab === "chat" && (
          <button
            type="button"
            className="aisw-icon aisw-back-btn"
            onClick={() => setActiveTab("home")}
            aria-label="Back to home"
          >
            <ArrowLeft size={16} />
          </button>
        )}
        {activeTab === "home" ? (
          config.logo ? (
            <img src={config.logo} alt="Company logo" className="aisw-logo" />
          ) : (
            <div className="aisw-logo-placeholder">Logo</div>
          )
        ) : null}
        {activeTab === "messages" && (
          <div className="aisw-header-title">Messages</div>
        )}
      </div>

      <div className="aisw-header-actions">
        {activeTab === "chat" && (
          <>
            <button
              className="aisw-icon aisw-menu-btn"
              type="button"
              ref={menuButtonRef}
              aria-label="More actions"
              aria-expanded={isMenuOpen}
              onClick={() => setIsMenuOpen((prev) => !prev)}
            >
              <MoreVertical size={16} />
            </button>
            {isMenuOpen && (
              <div className="aisw-menu" ref={menuRef} role="menu">
                <button
                  type="button"
                  className="aisw-menu-item"
                  onClick={handleDeleteConversation}
                >
                  Delete conversation
                </button>
              </div>
            )}
            {!isMobileView && (
              <button
                className="aisw-icon aisw-expand-btn"
                type="button"
                aria-label={isExpanded ? "Collapse chat width" : "Expand chat width"}
                aria-pressed={isExpanded}
                onClick={() => setIsExpanded((prev) => !prev)}
              >
                {isExpanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
              </button>
            )}
          </>
        )}
        <button
          className="aisw-icon"
          aria-label="Close chat"
          onClick={handleClose}
        >
          <X size={16} />
        </button>
      </div>
    </div>
  );
}
