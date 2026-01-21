#!/usr/bin/env python3
"""
Lambda handler wrapper for Audio Quality Analyzer
Uses AWS Lambda Web Adapter to run Flask app in Lambda

How it works:
1. AWS Lambda Web Adapter automatically detects Flask running on port 8080
2. API Gateway HTTP events are converted to HTTP requests and sent to Flask
3. Flask responses are converted back to Lambda responses
4. This handler is used for direct Lambda invocations (not via API Gateway)
"""

import os
import json
import logging

# Configure logging for Lambda
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Import Flask app (this will initialize it)
# The Web Adapter will automatically detect and start Flask on port 8080
# We import it here to ensure it's loaded when Lambda initializes
try:
    # Import lambda_app which initializes Flask for Lambda
    from lambda_app import app
    APP_LOADED = True
    logger.info("Flask app imported and initialized successfully for Lambda")
    
    # In Lambda, the Web Adapter will automatically:
    # 1. Detect Flask is running/listening on port 8080
    # 2. Start Flask if needed (auto-detection)
    # 3. Route API Gateway HTTP events to Flask
    # 4. Convert Flask responses to Lambda responses
    # We don't need to call app.run() here - the adapter handles it
except Exception as e:
    logger.error(f"Failed to import Flask app: {str(e)}")
    APP_LOADED = False

def handler(event, context):
    """
    Lambda handler entry point.
    
    When using AWS Lambda Web Adapter:
    - The adapter automatically runs Flask on port 8080
    - API Gateway HTTP events are converted to HTTP requests and routed to Flask
    - This handler is primarily for direct Lambda invocations
    
    Event types:
    1. Direct invocation: Simple dict without httpMethod/requestContext
    2. API Gateway REST: Contains httpMethod, path, headers, body
    3. API Gateway HTTP: Contains requestContext.http.method, rawPath, headers
    4. Function URL: Similar to API Gateway HTTP
    
    Returns:
        dict: Lambda response with statusCode, headers, and body
    """
    
    # Log the event type for debugging
    event_type = _detect_event_type(event)
    logger.info(f"Lambda invocation - Event type: {event_type}")
    
    # Check if Flask app loaded successfully
    if not APP_LOADED:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json'
            },
            'body': json.dumps({
                'error': 'Flask application failed to load',
                'message': 'Check Lambda logs for details'
            })
        }
    
    # Handle direct Lambda invocations (not via API Gateway)
    if event_type == 'direct':
        return _handle_direct_invocation(event, context)
    
    # For API Gateway events, the Web Adapter should handle routing
    # But we provide a fallback response in case the adapter isn't working
    if event_type in ['api_gateway_rest', 'api_gateway_http', 'function_url']:
        logger.warning(
            f"Received {event_type} event but Web Adapter should handle this. "
            "This may indicate Web Adapter is not configured correctly."
        )
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json'
            },
            'body': json.dumps({
                'message': 'AWS Lambda Web Adapter should handle API Gateway events',
                'note': 'If you see this, check Web Adapter configuration',
                'event_type': event_type,
                'endpoints': [
                    '/api/health',
                    '/api/upload',
                    '/api/upload-batch',
                    '/api/process-folder',
                    '/api/results'
                ]
            })
        }
    
    # Unknown event type
    return {
        'statusCode': 400,
        'headers': {
            'Content-Type': 'application/json'
        },
        'body': json.dumps({
            'error': 'Unknown event type',
            'event_keys': list(event.keys()) if isinstance(event, dict) else 'not a dict'
        })
    }


def _detect_event_type(event):
    """Detect the type of Lambda event"""
    if not isinstance(event, dict):
        return 'unknown'
    
    # API Gateway REST API
    if 'httpMethod' in event and 'path' in event:
        return 'api_gateway_rest'
    
    # API Gateway HTTP API or Function URL
    if 'requestContext' in event:
        request_context = event.get('requestContext', {})
        if 'http' in request_context or 'httpMethod' in request_context:
            return 'api_gateway_http'
        if 'functionUrl' in request_context:
            return 'function_url'
    
    # Direct invocation (simple dict, no API Gateway structure)
    return 'direct'


def _handle_direct_invocation(event, context):
    """Handle direct Lambda invocations (not via API Gateway)"""
    
    # Extract command/action from event if provided
    action = event.get('action', 'info')
    
    if action == 'health':
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json'
            },
            'body': json.dumps({
                'status': 'healthy',
                'service': 'Audio Quality Analyzer API',
                'environment': 'Lambda',
                'function_name': os.environ.get('AWS_LAMBDA_FUNCTION_NAME', 'unknown'),
                'memory_limit': os.environ.get('AWS_LAMBDA_FUNCTION_MEMORY_SIZE', 'unknown'),
                'region': os.environ.get('AWS_REGION', 'unknown')
            })
        }
    
    # Default: return API information
    return {
        'statusCode': 200,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': json.dumps({
            'message': 'Audio Quality Analyzer API',
            'service': 'AWS Lambda Function',
            'function_name': os.environ.get('AWS_LAMBDA_FUNCTION_NAME', 'unknown'),
            'endpoints': [
                {
                    'path': '/api/health',
                    'method': 'GET',
                    'description': 'Health check endpoint'
                },
                {
                    'path': '/api/upload',
                    'method': 'POST',
                    'description': 'Upload and process a single audio file'
                },
                {
                    'path': '/api/upload-batch',
                    'method': 'POST',
                    'description': 'Upload and process multiple audio files'
                },
                {
                    'path': '/api/process-folder',
                    'method': 'POST',
                    'description': 'Process files in a folder (requires S3 path)'
                },
                {
                    'path': '/api/results',
                    'method': 'GET',
                    'description': 'List all processing results'
                }
            ],
            'usage': {
                'api_gateway': 'Access via API Gateway HTTP API or REST API',
                'function_url': 'Access via Lambda Function URL',
                'direct': 'For direct invocations, use {"action": "health"} for health check'
            },
            'supported_formats': ['wav', 'mp3', 'flac', 'aac', 'ogg', 'm4a', 'opus'],
            'limits': {
                'max_file_size': os.environ.get('MAX_FILE_SIZE', '100000000'),
                'upload_folder': os.environ.get('UPLOAD_FOLDER', '/tmp/uploads'),
                'results_folder': os.environ.get('RESULTS_FOLDER', '/tmp/output')
            }
        })
    }
