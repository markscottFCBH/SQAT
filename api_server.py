#!/usr/bin/env python3
"""
REST API Server for Audio Quality Analyzer
Provides HTTP endpoints to upload and process audio files
"""

import os
import json
import glob
import threading
import numpy as np
import torch
import torchaudio
import librosa
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from utils.headless_logger import HeadlessLogger
from audio_analysis.analysis_pipeline import AnalysisPipeline

def convert_numpy_types(obj):
    """Recursively convert NumPy types to native Python types for JSON serialization"""
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {key: convert_numpy_types(value) for key, value in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [convert_numpy_types(item) for item in obj]
    else:
        return obj

app = Flask(__name__)
CORS(app)  # Enable CORS for web interface

# Detect if running in Lambda
IS_LAMBDA = os.environ.get('AWS_LAMBDA_FUNCTION_NAME') is not None
LAMBDA_TASK_ROOT = os.environ.get('LAMBDA_TASK_ROOT', '/app')

# Configuration - adjust paths based on environment
if IS_LAMBDA:
    # Lambda uses /tmp for temporary files (up to 10GB depending on memory allocation)
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', '/tmp/uploads')
    RESULTS_FOLDER = os.environ.get('RESULTS_FOLDER', '/tmp/output')
    # More conservative file size limit for Lambda (can be adjusted based on memory)
    MAX_FILE_SIZE = int(os.environ.get('MAX_FILE_SIZE', '100000000'))  # 100MB default
else:
    # Docker/local environment
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', '/app/uploads')
    RESULTS_FOLDER = os.environ.get('RESULTS_FOLDER', '/app/output')
    MAX_FILE_SIZE = int(os.environ.get('MAX_FILE_SIZE', '524288000'))  # 500MB default

ALLOWED_EXTENSIONS = {'wav', 'mp3', 'flac', 'aac', 'ogg', 'm4a', 'opus'}

# Create directories if they don't exist
# In Lambda, /tmp is ephemeral and cleared between invocations
# We create directories on each import to ensure they exist
try:
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    if IS_LAMBDA:
        logger.info(f"Lambda: Created directories {UPLOAD_FOLDER} and {RESULTS_FOLDER}")
except Exception as e:
    if IS_LAMBDA:
        logger.error(f"Lambda: Failed to create directories: {str(e)}")
    else:
        print(f"Warning: Failed to create directories: {str(e)}")

# Default analysis configuration
DEFAULT_CONFIG = {
    'confidence_threshold': 0.7,
    'thresholds_yaml_path': 'quality_thresholds.yml',
    'normalized_noise_lufs_threshold': -32.0,
    'amplitude': {
        'enabled': True,
        'min_db': -60,
        'max_db': -3,
        'target_lufs': -23
    },
    'reverb': {
        'enabled': True,
        'rt60_threshold': 1.0,
        'rt60_analysis': False,
        'reverb_ratio_analysis': True,
        'spectral_clarity_analysis': True,
        'reverb_ratio_downsample_hz': 8000,
        'reverb_ratio_bandpass_low_hz': 200,
        'reverb_ratio_bandpass_high_hz': 4000
    },
    'frequency': {
        'enabled': True,
        'low_cutoff': 80,
        'high_cutoff': 15000
    },
    'noise': {
        'enabled': True,
        'snr_threshold': 20,
        'hum_peak_ratio_target': 50.0,
        'hum_persistence_min': 0.4,
        'hum_persistence_ratio_min': 0.5,
        'hum_stability_max_cv': 0.6,
        'plosive_target_sr': 16000,
        'plosive_frame_ms': 20.0,
        'plosive_hop_ms': 10.0,
        'plosive_ratio_min': 5.0,
        'plosive_low_db_min': -33.0,
        'plosive_broad_db_min': -42.0,
        'plosive_low_broad_ratio_min': 0.75,
        'plosive_mid_broad_ratio_max': 0.35,
        'plosive_min_gap_s': 0.08,
        'plosive_max_duration_s': 0.25,
        'plosive_attack_db': 6.0,
        'plosive_db_over_median': 12.0,
        'plosive_median_window_s': 0.6
    },
    'clarity': {
        'enabled': True,
        'presence_target_ratio': 0.02,
        'tilt_min_db_per_oct': -20.0,
        'tilt_max_db_per_oct': -3.0,
        'vad_enabled': True,
        'vad_frame_ms': 30.0,
        'vad_hop_ms': 10.0,
        'vad_energy_db': -35.0,
        'vad_zcr_min': 0.02,
        'vad_zcr_max': 0.2,
        'vad_min_ratio': 0.2,
        'vad_min_frames': 5
    },
    'internal_mic': {
        'enabled': True,
        'reverb_ratio_min': 0.4,
        'peak_dbfs_min': 0.1,
        'clipping_pct_min': 0.01,
        'harshness_colors': ['yellow', 'red']
    }
}

# Thread-safe logger
# In Lambda, use Python's logging module for CloudWatch integration
# In Docker/local, use HeadlessLogger
if IS_LAMBDA:
    import logging
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    # Lambda automatically sends logs to CloudWatch
else:
    logger = HeadlessLogger()

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def process_audio_file(file_path, config=None):
    """Process a single audio file and return results (headless version)"""
    if config is None:
        config = DEFAULT_CONFIG.copy()
    
    filename = os.path.basename(file_path)
    logger.info(f"Processing file: {filename}")
    
    try:
        # Load audio file - try torchaudio first, fallback to librosa if needed
        try:
            waveform, sample_rate = torchaudio.load(file_path)
            # Convert to mono if stereo
            if waveform.shape[0] > 1:
                waveform = torch.mean(waveform, dim=0, keepdim=True)
            # Convert to numpy for analysis
            audio_data = waveform.numpy().squeeze()
        except Exception as load_error:
            # Fallback to librosa if torchaudio fails
            logger.warning(f"torchaudio.load failed for {filename}, trying librosa: {str(load_error)}")
            try:
                audio_data, sample_rate = librosa.load(file_path, sr=None, mono=True)
                logger.info(f"Successfully loaded {filename} using librosa")
            except Exception as librosa_error:
                error_msg = f"Failed to load audio file with both torchaudio and librosa. torchaudio error: {str(load_error)}, librosa error: {str(librosa_error)}"
                logger.error(error_msg)
                raise Exception(error_msg)
        
        pipeline = AnalysisPipeline(config, logger, include_none_measurements=True)
        return pipeline.analyze(audio_data, sample_rate, filename=filename)
        
    except Exception as e:
        logger.error(f"Error analyzing {filename}: {str(e)}")
        return {
            'filename': filename,
            'sample_rate': 0,
            'duration': 0,
            'amplitude_score': 0.0,
            'reverb_score': 0.0,
            'frequency_score': 0.0,
            'noise_score': 0.0,
            'overall_confidence': 0.0,
            'ratings': {},
            'overall_color': None,
            'overall_reason': None,
            'overall_acceptable': None,
            'overall_pass': False,
            'error': str(e)
        }

@app.route('/')
def index():
    """Serve the web interface"""
    try:
        # In Lambda, files are in LAMBDA_TASK_ROOT
        # In Docker/local, files are in /app
        base_path = LAMBDA_TASK_ROOT if IS_LAMBDA else '/app'
        return send_from_directory(base_path, 'api_web_interface.html')
    except:
        # Fallback if file not found
        return '''
        <!DOCTYPE html>
        <html>
        <head><title>Audio Quality Analyzer API</title></head>
        <body style="font-family: Arial; padding: 20px; background: #1e1e1e; color: white;">
        <h1>Audio Quality Analyzer API</h1>
        <p>API Server is running. Use the following endpoints:</p>
        <ul>
        <li>POST /api/upload - Upload and process a single file</li>
        <li>POST /api/upload-batch - Upload and process multiple files</li>
        <li>POST /api/process-folder - Process files in a folder</li>
        <li>GET /api/results - List all results</li>
        <li>GET /api/health - Health check</li>
        </ul>
        <p>Web interface file not found. Please check api_web_interface.html is in the container.</p>
        </body>
        </html>
        '''

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    health_info = {
        'status': 'healthy',
        'service': 'Audio Quality Analyzer API',
        'version': '1.0.0',
        'environment': 'Lambda' if IS_LAMBDA else 'Docker/Local'
    }
    
    # Add Lambda-specific information
    if IS_LAMBDA:
        health_info.update({
            'function_name': os.environ.get('AWS_LAMBDA_FUNCTION_NAME', 'unknown'),
            'memory_limit': os.environ.get('AWS_LAMBDA_FUNCTION_MEMORY_SIZE', 'unknown'),
            'region': os.environ.get('AWS_REGION', 'unknown'),
            'upload_folder': UPLOAD_FOLDER,
            'results_folder': RESULTS_FOLDER,
            'max_file_size_mb': MAX_FILE_SIZE / (1024 * 1024)
        })
    
    return jsonify(health_info)

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Upload and process a single audio file"""
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({
                'error': f'File type not allowed. Supported: {", ".join(ALLOWED_EXTENSIONS)}'
            }), 400
        
        # Check file size before saving (Lambda has limits)
        # Note: request.content_length may not be available for multipart/form-data
        # We'll check after saving and delete if too large
        filename = secure_filename(file.filename)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        # Save uploaded file
        file.save(file_path)
        
        # Check file size after saving
        file_size = os.path.getsize(file_path)
        if file_size > MAX_FILE_SIZE:
            os.remove(file_path)  # Clean up
            return jsonify({
                'error': f'File too large. Maximum size: {MAX_FILE_SIZE / (1024*1024):.1f}MB, got: {file_size / (1024*1024):.1f}MB'
            }), 400
        
        if IS_LAMBDA:
            logger.info(f"Lambda: Saved file {filename} ({file_size / (1024*1024):.2f}MB) to {file_path}")
        
        # Get custom config from request if provided
        config = DEFAULT_CONFIG.copy()
        if 'config' in request.form:
            try:
                custom_config = json.loads(request.form['config'])
                config.update(custom_config)
            except json.JSONDecodeError:
                pass  # Use default config if JSON is invalid
        
        config['input_folder'] = UPLOAD_FOLDER
        
        # Process the file
        logger.info(f"Processing uploaded file: {filename}")
        result = process_audio_file(file_path, config)
        
        # Add file path to result
        result['file_path'] = file_path
        result['uploaded_filename'] = filename
        
        # Convert NumPy types to native Python types for JSON serialization
        result = convert_numpy_types(result)
        
        # Save result to JSON file
        result_file = os.path.join(RESULTS_FOLDER, f"{os.path.splitext(filename)[0]}_result.json")
        with open(result_file, 'w') as f:
            json.dump(result, f, indent=2)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'result': result,
            'result_file': result_file
        })
        
    except Exception as e:
        logger.error(f"Error processing file: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/upload-batch', methods=['POST'])
def upload_batch():
    """Upload and process multiple audio files"""
    try:
        if 'files' not in request.files:
            return jsonify({'error': 'No files provided'}), 400
        
        files = request.files.getlist('files')
        if not files:
            return jsonify({'error': 'No files selected'}), 400
        
        # Get custom config from request if provided
        config = DEFAULT_CONFIG.copy()
        if 'config' in request.form:
            try:
                custom_config = json.loads(request.form['config'])
                config.update(custom_config)
            except json.JSONDecodeError:
                pass
        
        config['input_folder'] = UPLOAD_FOLDER
        
        results = []
        uploaded_files = []
        
        # Save all files first
        for file in files:
            if file.filename == '':
                continue
            
            if not allowed_file(file.filename):
                results.append({
                    'filename': file.filename,
                    'success': False,
                    'error': 'File type not allowed'
                })
                continue
            
            filename = secure_filename(file.filename)
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            
            # Save file
            file.save(file_path)
            
            # Check file size (important for Lambda with /tmp limits)
            file_size = os.path.getsize(file_path)
            if file_size > MAX_FILE_SIZE:
                os.remove(file_path)  # Clean up oversized file
                results.append({
                    'filename': filename,
                    'success': False,
                    'error': f'File too large. Maximum: {MAX_FILE_SIZE / (1024*1024):.1f}MB, got: {file_size / (1024*1024):.1f}MB'
                })
                continue
            
            uploaded_files.append((filename, file_path))
            if IS_LAMBDA:
                logger.info(f"Lambda: Saved file {filename} ({file_size / (1024*1024):.2f}MB)")
        
        # Process each file
        for filename, file_path in uploaded_files:
            try:
                logger.info(f"Processing file: {filename}")
                result = process_audio_file(file_path, config)
                result['file_path'] = file_path
                result['uploaded_filename'] = filename
                
                # Convert NumPy types to native Python types for JSON serialization
                result = convert_numpy_types(result)
                
                # Save result
                result_file = os.path.join(RESULTS_FOLDER, f"{os.path.splitext(filename)[0]}_result.json")
                with open(result_file, 'w') as f:
                    json.dump(result, f, indent=2)
                
                results.append({
                    'filename': filename,
                    'success': True,
                    'result': result,
                    'result_file': result_file
                })
            except Exception as e:
                logger.error(f"Error processing {filename}: {str(e)}")
                results.append({
                    'filename': filename,
                    'success': False,
                    'error': str(e)
                })
        
        return jsonify({
            'success': True,
            'total_files': len(uploaded_files),
            'results': results
        })
        
    except Exception as e:
        logger.error(f"Error in batch processing: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/process-folder', methods=['POST'])
def process_folder():
    """Process all audio files in a specified folder (must be mounted)"""
    try:
        data = request.get_json()
        folder_path = data.get('folder_path', '')
        
        if not folder_path:
            return jsonify({'error': 'folder_path is required'}), 400
        
        if not os.path.isdir(folder_path):
            return jsonify({'error': f'Folder not found: {folder_path}'}), 404
        
        # Get custom config if provided
        config = DEFAULT_CONFIG.copy()
        if 'config' in data:
            config.update(data['config'])
        
        # Find all audio files
        audio_files = []
        for ext in ALLOWED_EXTENSIONS:
            pattern = os.path.join(folder_path, f"*.{ext}")
            audio_files.extend(glob.glob(pattern, recursive=False))
        
        if not audio_files:
            return jsonify({'error': 'No audio files found in folder'}), 404
        
        # Process files
        results = []
        for file_path in sorted(audio_files):
            try:
                result = process_audio_file(file_path, config)
                results.append(result)
            except Exception as e:
                logger.error(f"Error processing {file_path}: {str(e)}")
                results.append({
                    'filename': os.path.basename(file_path),
                    'success': False,
                    'error': str(e)
                })
        
        return jsonify({
            'success': True,
            'folder_path': folder_path,
            'total_files': len(audio_files),
            'results': results
        })
        
    except Exception as e:
        logger.error(f"Error processing folder: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/results/<filename>', methods=['GET'])
def get_result(filename):
    """Get a specific result file"""
    result_file = os.path.join(RESULTS_FOLDER, filename)
    if os.path.exists(result_file):
        return send_from_directory(RESULTS_FOLDER, filename)
    return jsonify({'error': 'Result file not found'}), 404

@app.route('/api/results', methods=['GET'])
def list_results():
    """List all available result files"""
    results = []
    if os.path.exists(RESULTS_FOLDER):
        for filename in os.listdir(RESULTS_FOLDER):
            if filename.endswith('.json'):
                file_path = os.path.join(RESULTS_FOLDER, filename)
                results.append({
                    'filename': filename,
                    'size': os.path.getsize(file_path),
                    'modified': os.path.getmtime(file_path)
                })
    
    return jsonify({
        'success': True,
        'results': sorted(results, key=lambda x: x['modified'], reverse=True)
    })

if __name__ == '__main__':
    # Only run Flask server if not in Lambda
    # In Lambda, the Web Adapter will handle starting Flask on port 8080
    if IS_LAMBDA:
        print("Running in Lambda - Flask will be started by Lambda Web Adapter")
        print(f"Upload folder: {UPLOAD_FOLDER}")
        print(f"Results folder: {RESULTS_FOLDER}")
        print("Lambda Web Adapter will start Flask on port 8080")
        # Don't call app.run() in Lambda - Web Adapter handles it
        # Just keep the module loaded
    else:
        # Local/Docker execution - start Flask server normally
        port = int(os.environ.get('PORT', 5000))
        print("Starting Audio Quality Analyzer API Server...")
        print(f"Upload folder: {UPLOAD_FOLDER}")
        print(f"Results folder: {RESULTS_FOLDER}")
        print(f"API available at http://localhost:{port}")
        print(f"Web interface available at http://localhost:{port}/")
        
        app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
