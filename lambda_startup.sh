#!/bin/bash
# Lambda startup script for Flask app
# This script starts Flask on port 8080 for AWS Lambda Web Adapter

# Set Flask to run on port 8080 (required by Lambda Web Adapter)
export PORT=8080

# Start Flask app in background
# The Web Adapter will detect it and route API Gateway events to it
python -c "
from api_server import app
import os
port = int(os.environ.get('PORT', 8080))
app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
" &

# Keep the script running
wait
