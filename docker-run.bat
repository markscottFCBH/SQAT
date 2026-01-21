@echo off
REM Quick start script for Docker on Windows
REM This script builds and runs the Audio Quality Analyzer in Docker

echo Building Docker image...
docker-compose build

if errorlevel 1 (
    echo.
    echo Build failed! Please check the error messages above.
    pause
    exit /b 1
)

echo.
echo Starting container in VNC mode...
echo You can connect to the GUI using a VNC viewer at localhost:5900
echo.
echo Recommended VNC viewers:
echo   - TightVNC: https://www.tightvnc.com/
echo   - RealVNC: https://www.realvnc.com/
echo.

REM Create directories if they don't exist
if not exist "audio_files" mkdir audio_files
if not exist "output" mkdir output

docker-compose up

pause
