import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  define: {
    "process.env.NODE_ENV": "\"production\"",
    "process.env": "{}",
  },
  build: {
    lib: {
      entry: "src/embed.jsx",
      name: "AISupportWidget",
      formats: ["iife"],
      fileName: () => "ai-support-widget.iife.js",
    },
    rollupOptions: {
      external: [],
    },
  },
});
