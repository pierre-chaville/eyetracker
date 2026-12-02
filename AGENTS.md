# AGENTS.md — Eye Tracker – Communication Assistant for Rett Syndrome

An application that uses eye tracking and AI (LLMs) to assist people with Rett syndrome in communicating through eye gaze.

## Architecture

- **Frontend**: Vue.js 3 with Tailwind CSS and Headless UI (port 5173)
- **Backend**: Python FastAPI with uvicorn (port 8080)
- **Bridge**: C# .NET 8 Tobii gaze WebSocket server (port 8765)
- **Launcher**: Python Tkinter desktop GUI to manage all services

## Detailed rules by area — read before editing

These files contain the detailed conventions. They are mandatory:

- **Before creating or modifying any file under `backend/`** → read `.claude/rules/backend.md` (applies to everything under `backend/`).
- **Before creating or modifying any file under `frontend/`** → read `.claude/rules/frontend.md` (applies to everything under `frontend/`).

(Claude Code loads these automatically based on the files touched; other agents must open them explicitly.)

