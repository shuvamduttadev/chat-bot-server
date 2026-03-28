<!DOCTYPE html>
<html lang="en">

<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Chat Widget Demo</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" rel="stylesheet" integrity="sha384-sRIl4kxILFvY47J16cr9ZwB07vP4J8+LH7qKQnuqkuIAvNWLzeN8tE5YBujZqJLB" crossorigin="anonymous">
</head>

<body style="font-family: Arial, sans-serif; background: #ffffff;">
  <script src="widget/dist/ai-support-widget.iife.js"></script>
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

  <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js" integrity="sha384-FKyoEForCGlyvwx9Hj09JcYn3nv7wiPVlz7YYwJrWVcXK/BmnVDxM+D2scQbITxI" crossorigin="anonymous"></script>
</body>

</html>