@echo off
chcp 65001 >nul
echo Stopping the AI-Predictive-Maintenance application (port 5000)...
setlocal enabledelayedexpansion
set FOUND=0
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":5000" ^| findstr "LISTENING"') do (
  echo Killing process on port 5000 (PID %%p)
  taskkill /PID %%p /F >nul 2>nul
  set FOUND=1
)
if "!FOUND!"=="0" echo No running application found on port 5000.
echo Done.
timeout /t 2 >nul
