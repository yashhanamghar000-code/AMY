@echo off
rem Starts the AMY UI on http://127.0.0.1:5173 (proxies /api and /ws to :8000).
cd /d "%~dp0..\..\..\AMY-frontend"
npm run dev
