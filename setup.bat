@echo off
REM Sound Quality Assessment Tool v1 - Windows Setup Script
REM This script creates a virtual environment and installs dependencies

echo.
echo ========================================
echo Sound Quality Assessment Tool v1 Setup
echo ========================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.10+ and try again
    echo https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Checking Python version...
python -c "import sys; print(f'Python {sys.version}')"
python -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo ERROR: Python 3.10 or higher is required
    pause
    exit /b 1
)

echo.
echo Creating virtual environment...
if exist "venv" (
    echo Virtual environment already exists, removing old one...
    rmdir /s /q venv
)

python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

echo.
echo Activating virtual environment...
call venv\Scripts\activate.bat

echo.
echo Upgrading pip...
python -m pip install --upgrade pip

echo.
echo Installing dependencies from requirements.txt...
set TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
pip install -r requirements.txt --extra-index-url %TORCH_INDEX_URL%
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    echo Please check requirements.txt and try again
    pause
    exit /b 1
)

echo.
echo NOTE: This tool also needs ffmpeg, libsndfile, and PortAudio available on PATH.
echo       If audio loading fails, install those system libraries first.

echo.
echo ========================================
echo Setup completed successfully!
echo ========================================
echo.
echo To run the application:
echo   1. Run: run.bat
echo   2. Or manually: 
echo      - venv\Scripts\activate.bat
echo      - python main.py
echo.
pause
