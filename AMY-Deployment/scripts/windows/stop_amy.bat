@echo off
rem Stops whatever listens on the AMY dev ports (8000 API, 5173 UI).
for %%P in (8000 5173) do (
  for /f "tokens=5" %%I in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do taskkill /PID %%I /F >nul 2>&1
)
echo AMY dev servers stopped.
