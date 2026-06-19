@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Python virtual environment not found: %PYTHON%
    exit /b 1
)

"%PYTHON%" -c "import PyInstaller" >nul 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    "%PYTHON%" -m pip install pyinstaller
    if errorlevel 1 exit /b 1
)

"%PYTHON%" -m PyInstaller --clean --noconfirm launcher.spec
if errorlevel 1 exit /b 1

echo Built dist\StoreManagerLauncher\StoreManagerLauncher.exe
