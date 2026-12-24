@echo off
setlocal
cd /d "%~dp0"
set "YADI_PYTHON=%~dp0venv\Scripts\pythonw.exe"
if not exist "%YADI_PYTHON%" set "YADI_PYTHON=%~dp0..\Rope-Bronze\venv\Scripts\pythonw.exe"
if not exist "%YADI_PYTHON%" (
  echo Python environment missing. Please see README.md.
  pause
  exit /b 1
)
start "" "%YADI_PYTHON%" "%~dp0Start-Rope.pyw"
