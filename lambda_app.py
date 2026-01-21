#!/usr/bin/env python3
"""
Lambda app initialization for AWS Lambda Web Adapter
This module ensures Flask starts correctly when the Lambda container initializes
"""

import os
import threading
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Import Flask app
from api_server import app

# Lambda Web Adapter will automatically detect Flask and start it on port 8080
# We just need to ensure the app is imported and ready
def init_lambda_app():
    """Initialize Flask app for Lambda"""
    port = int(os.environ.get('PORT', 8080))
    logger.info(f"Flask app initialized for Lambda on port {port}")
    return app

# Initialize the app
app = init_lambda_app()

# The Lambda Web Adapter will automatically:
# 1. Detect Flask is imported
# 2. Start Flask on port 8080
# 3. Route API Gateway events to Flask
# 4. Convert Flask responses to Lambda responses
