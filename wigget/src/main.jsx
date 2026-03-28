import React from "react";
import { createRoot } from "react-dom/client";
import Widget from "./Widget.jsx";

const root = createRoot(document.getElementById("root"));

root.render(
  <Widget
    config={{
      appId: "demo-app",
      endpoint: "http://localhost:8000",
      title: "Vicky S",
      subtitle: "Support Specialist",
      greeting: "Hello! How can I help you today?",
      colors: {
        primary: "#B86B4B",
        primaryDark: "#8F4E36",
        accent: "#FCE8DE",
        surface: "#FFFFFF",
        surfaceAlt: "#FFF6F0",
        border: "#E6C9BC",
        text: "#3B2F2A",
        muted: "#7A6C65",
      },
    }}
  />
);
