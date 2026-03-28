# AI Support Widget (React)

## Dev
```powershell
npm install
npm run dev
```

## Build embeddable bundle
```powershell
npm run build
```

The bundle will be at `widget/dist/ai-support-widget.iife.js`.

## Embed on any website
Add this snippet to your page:

```html
<script src="/path/to/ai-support-widget.iife.js"></script>
<script>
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
</script>
```

The widget mounts using Shadow DOM by default for style isolation.
