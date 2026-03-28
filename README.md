# AI Support Agent Widget + FastAPI Server

This repo now contains two projects:

- `server/` FastAPI backend using the OpenAI Python SDK
- `widget/` React embeddable widget bundle

## Quick start
1. Server
   - Create `server/.env` from `server/.env.example` and add `OPENAI_API_KEY`.
   - Run:

```powershell
cd server
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

2. Widget
   - Build the widget:

```powershell
cd widget
npm install
npm run build
```

3. Embed
Use `widget/dist/ai-support-widget.iife.js` on any website and call `window.AISupportWidget.init(...)`.

See `widget/README.md` for the full snippet.
