@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\pdf-to-web.exe" (
  echo PDF to Web is not set up in this folder.
  echo.
  echo Run Setup PDF to Web.bat first, or follow WINDOWS-START-HERE.md.
  echo.
  pause
  exit /b 1
)

echo Starting PDF to Web...
echo Leave this window open while using the application. Use Quit PDF to Web in the app to exit.
echo.

".venv\Scripts\pdf-to-web.exe" serve
if errorlevel 1 pause
