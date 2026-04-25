import React from "react";
import { formatBytes, IMAGE_EXTS } from "../utils/chatHelpers";

export default function FileChip({ file }) {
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
