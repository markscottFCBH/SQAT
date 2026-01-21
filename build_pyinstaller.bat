@echo off
setlocal

set "ROOT=%~dp0"
cd /d "%ROOT%"

set "VENV_DIR=%ROOT%.packaging"
set "PYTHON_EXE=%VENV_DIR%Scripts\python.exe"

if not exist "%PYTHON_EXE%" (
  echo Creating venv at %VENV_DIR%
  python -m venv "%VENV_DIR%"
  if errorlevel 1 (
    echo Failed to create venv.
    exit /b 1
  )
)

echo Using %PYTHON_EXE%
"%PYTHON_EXE%" -m pip install --upgrade pip
if errorlevel 1 exit /b 1

echo Installing PyTorch CPU wheels...
"%PYTHON_EXE%" -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1+cpu torchaudio==2.5.1+cpu
if errorlevel 1 exit /b 1

echo Installing requirements...
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo Installing PyInstaller...
"%PYTHON_EXE%" -m pip install pyinstaller
if errorlevel 1 exit /b 1

echo Cleaning previous build outputs...
if exist "build\AudioQualityAnalyzer" rmdir /s /q "build\AudioQualityAnalyzer"
if exist "dist\AudioQualityAnalyzer" rmdir /s /q "dist\AudioQualityAnalyzer"
if exist "dist\AudioQualityAnalyzer.zip" del /f /q "dist\AudioQualityAnalyzer.zip"

echo Building with PyInstaller...
"%PYTHON_EXE%" -m PyInstaller --noconsole --onedir --name "AudioQualityAnalyzer" --add-data "quality_thresholds.yml;." main.py
if errorlevel 1 exit /b 1

echo Creating zip at dist\AudioQualityAnalyzer.zip...
powershell -NoProfile -Command "Compress-Archive -Path 'dist\AudioQualityAnalyzer\*' -DestinationPath 'dist\AudioQualityAnalyzer.zip' -Force"
if errorlevel 1 exit /b 1

echo Done.
