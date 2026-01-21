#!/bin/bash
# Audio Quality Analyzer - macOS/Linux Launcher
# This script activates the virtual environment and runs the application

if [ ! -f "venv/bin/activate" ]; then
    echo "ERROR: Virtual environment not found"
    echo "Please run ./setup.sh first to install dependencies"
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

# Check if main.py exists
if [ ! -f "main.py" ]; then
    echo "ERROR: main.py not found"
    echo "Make sure you're running this from the audio_qa directory"
    exit 1
fi

# Run the application
echo "Starting Audio Quality Analyzer..."
python main.py