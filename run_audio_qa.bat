@echo off
echo Starting Audio Quality Analyzer...
cd /d "%~dp0"
call venv\Scripts\activate.bat
python main.py
pause
