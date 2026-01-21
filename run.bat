@echo off
REM Audio Quality Analyzer - Windows Launcher
REM This script activates the virtual environment and runs the application

set "VENV_DIR="
if exist "venv\Scripts\activate.bat" set "VENV_DIR=venv"
if exist ".venv\Scripts\activate.bat" set "VENV_DIR=.venv"

if "%VENV_DIR%"=="" (
    echo ERROR: Virtual environment not found
    echo Please run setup.bat or create .venv to install dependencies
    pause
    exit /b 1
)

REM Activate virtual environment
call "%VENV_DIR%\Scripts\activate.bat"

REM Check if main.py exists
if not exist "main.py" (
    echo ERROR: main.py not found
    echo Make sure you're running this from the audio_qa directory
    pause
    exit /b 1
)

REM Run the application
echo Starting Sound Quality Assessment Tool...
python main.py

REM Keep window open if there's an error
if errorlevel 1 (
    echo.
    echo Application exited with error
    pause
)
