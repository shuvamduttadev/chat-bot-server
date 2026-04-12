'use client'

import Script from 'next/script'

export default function AIWidget() {
  return (
    <Script
      src="/js/ai-support-widget.iife.js"
      strategy="afterInteractive"
      onReady={() => {
        // This ensures the script is loaded before calling .init()
        if (window.AISupportWidget) {
          window.AISupportWidget.init({
            appId: "demo-app",
            endpoint: "http://localhost:8000",
            position: "bottom-right",
            title: "Vicky S",
            subtitle: "Support Specialist",
            colors: {
              primary: "#B86B4B",
              primaryDark: "#8F4E36",
              accent: "#FCE8DE",
              surface: "#FFFFFF",
              surfaceAlt: "#FFF6F0",
              border: "#E6C9BC",
              text: "#3B2F2A",
              muted: "#7A6C65"
            }
          });
        }
      }}
    />
  )
}
