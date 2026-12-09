@echo off
rem Starts the AMY API on http://127.0.0.1:8000 (docs at /docs).
cd /d "%~dp0..\..\..\AMY-backend"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
