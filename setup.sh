#!/bin/bash
# Audio Quality Analyzer - macOS/Linux Setup Script
# This script creates a virtual environment and installs dependencies

echo
echo "========================================"
echo "Audio Quality Analyzer Setup"
echo "========================================"
echo

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "ERROR: Python is not installed or not in PATH"
        echo "Please install Python 3.8+ and try again"
        echo "https://www.python.org/downloads/"
        exit 1
    else
        PYTHON_CMD="python"
    fi
else
    PYTHON_CMD="python3"
fi

echo "Checking Python version..."
$PYTHON_CMD --version

# Check Python version is 3.8+
VERSION_CHECK=$($PYTHON_CMD -c "import sys; print('ok' if sys.version_info >= (3, 8) else 'fail')")
if [ "$VERSION_CHECK" != "ok" ]; then
    echo "ERROR: Python 3.8 or higher is required"
    exit 1
fi

echo
echo "Creating virtual environment..."
if [ -d "venv" ]; then
    echo "Virtual environment already exists, removing old one..."
    rm -rf venv
fi

$PYTHON_CMD -m venv venv
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to create virtual environment"
    exit 1
fi

echo
echo "Activating virtual environment..."
source venv/bin/activate

echo
echo "Upgrading pip..."
python -m pip install --upgrade pip

echo
echo "Installing dependencies from requirements.txt..."
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install dependencies"
    echo "Please check requirements.txt and try again"
    exit 1
fi

echo
echo "========================================"
echo "Setup completed successfully!"
echo "========================================"
echo
echo "To run the application:"
echo "  1. Run: ./run.sh"
echo "  2. Or manually:"
echo "     - source venv/bin/activate"
echo "     - python main.py"
echo