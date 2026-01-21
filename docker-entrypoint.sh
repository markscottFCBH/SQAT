#!/bin/bash
# Docker entrypoint script for Audio Quality Analyzer

# Start API server in background
echo "Starting API server on port 5000..."
python api_server.py &
API_PID=$!

# Wait a moment for API to start
sleep 2

# Check if API-only mode is requested
if [ "$1" = "api-only" ]; then
    echo "Running in API-only mode (no GUI)"
    echo "API server available at http://localhost:5000"
    echo "Web interface: http://localhost:5000/"
    # Keep container running
    wait $API_PID
elif [ "$1" = "vnc" ]; then
    echo "Starting in VNC mode..."
    # Start virtual framebuffer
    Xvfb :99 -screen 0 1920x1080x24 &
    export DISPLAY=:99
    
    # Start window manager
    fluxbox &
    
    # Start VNC server
    x11vnc -display :99 -nopw -listen localhost -xkb -forever -shared &
    
    echo "VNC server started on port 5900"
    echo "Connect using a VNC viewer to localhost:5900"
    echo "API server available at http://localhost:5000"
    
    # Run the GUI application (if it fails, container keeps running)
    python main.py || {
        echo "GUI failed to start, but API server is still running"
        echo "API server available at http://localhost:5000"
        wait $API_PID
    }
else
    # Normal mode - try X11, fallback to API-only
    echo "Starting in X11 mode..."
    echo "API server available at http://localhost:5000"
    python main.py || {
        echo "GUI failed to start, but API server is still running"
        echo "API server available at http://localhost:5000"
        wait $API_PID
    }
fi
