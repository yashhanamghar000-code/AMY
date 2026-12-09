@echo off
rem Opens backend and frontend in two windows.
start "AMY backend" cmd /k "%~dp0start_backend.bat"
start "AMY frontend" cmd /k "%~dp0start_frontend.bat"
echo AMY is starting: open http://127.0.0.1:5173
