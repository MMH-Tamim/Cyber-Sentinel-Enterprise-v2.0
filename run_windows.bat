@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYVER="
for %%V in (3.14 3.13 3.12 3.11) do (
  py -%%V -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)" >nul 2>&1
  if not errorlevel 1 if not defined PYVER set "PYVER=%%V"
)
if not defined PYVER (
  echo ERROR: Python 3.11, 3.12, 3.13 or 3.14 is required.
  echo Install a supported Python version and ensure the Python Launcher is available.
  exit /b 1
)
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -c "import sys; assert (3,11) <= sys.version_info[:2] < (3,15)" >nul 2>&1
  if errorlevel 1 (
    echo Existing virtual environment uses an unsupported Python version. Recreating it...
    rmdir /s /q .venv
  )
)
if not exist .venv\Scripts\python.exe py -%PYVER% -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -e ".[dev]"
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m app.cli serve
endlocal
