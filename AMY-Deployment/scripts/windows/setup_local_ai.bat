@echo off
rem Set up and check the local AI models (wraps setup_local_ai.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_local_ai.ps1" %*
pause
