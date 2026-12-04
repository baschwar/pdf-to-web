@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"

echo PDF to Web 0.7.2rc1 - Windows setup
echo This installs the tested Python packages in this folder's .venv.
echo.

where py >nul 2>nul
if errorlevel 1 goto missing_python
py -3.12 -c "import struct,sys; raise SystemExit(0 if sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8 else 1)" >nul 2>nul
if errorlevel 1 goto missing_python
where java >nul 2>nul
if errorlevel 1 goto missing_java
where pdfinfo >nul 2>nul
if errorlevel 1 goto missing_poppler
where pdftoppm >nul 2>nul
if errorlevel 1 goto missing_poppler

if exist ".venv" goto check_environment
py -3.12 -m venv .venv
if errorlevel 1 goto failed

:check_environment
if not exist ".venv\Scripts\python.exe" goto wrong_environment
".venv\Scripts\python.exe" -c "import struct,sys; raise SystemExit(0 if sys.version_info[:2] == (3,12) and struct.calcsize('P') == 8 else 1)" >nul 2>nul
if errorlevel 1 goto wrong_environment
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -c requirements-tested.txt -e ".[test]"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto failed

where node >nul 2>nul
if errorlevel 1 goto skip_preview
where npm.cmd >nul 2>nul
if errorlevel 1 goto skip_preview
node -e "const v=process.versions.node.split('.').map(Number); process.exit(v[0]>20 || (v[0]===20 && v[1]>=19) ? 0 : 1)"
if errorlevel 1 goto skip_preview
call npm.cmd ci --ignore-scripts
if errorlevel 1 goto failed
goto doctor

:skip_preview
echo.
echo Node.js 20.19 or newer and npm are optional for WordPress Preview.
echo Install them and rerun setup to enable that preview. Semantic HTML remains available.

:doctor
".venv\Scripts\pdf-to-web.exe" doctor
if errorlevel 1 goto failed
echo.
echo Setup complete. Open Launch PDF to Web.bat to start the application.
echo See WINDOWS-START-HERE.md for the test checklist.
pause
exit /b 0

:missing_python
echo Install 64-bit Python 3.12 with the Python launcher, then rerun setup.
goto prerequisite_failed

:missing_java
echo Install Java 11 or newer and add java.exe to PATH, then rerun setup.
goto prerequisite_failed

:missing_poppler
echo Install Poppler and add the folder containing pdfinfo.exe and pdftoppm.exe to PATH.
goto prerequisite_failed

:wrong_environment
echo This folder contains an incompatible virtual environment.
echo Extract the release into a fresh folder and run setup there.
goto prerequisite_failed

:failed
echo.
echo Setup did not finish. Keep the error text above and report the failed step.
goto finish_failed

:prerequisite_failed
echo Open WINDOWS-START-HERE.md for prerequisites. Reopen this script after installing them.

:finish_failed
pause
exit /b 1
